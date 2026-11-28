"""Portable first-order proof certificates with strict decoding and verification."""
import json
from pathlib import Path

from logos.logic.first_order import Var, alpha_equivalent, format_formula, format_term
from logos.parser.first_order import parse_formula, parse_term
from logos.verification.fol_kernel import FOLProofError, ProofNode, verify

SCHEMA = 'logos-fol-proof-v1'
MAX_BYTES = 4_000_000
MAX_NODES = 10000


def _encode(node):
    data = {'formula': format_formula(node.formula, ascii=True), 'rule': node.rule,
            'children': [_encode(c) for c in node.children]}
    if node.term is not None:
        data['term'] = format_term(node.term)
    if node.template is not None:
        data['template'] = format_formula(node.template, ascii=True)
    if node.variable is not None:
        data['variable'] = node.variable.name
    return data


def save(path, root, premises, goal):
    verify(root, premises, goal)
    data = {'schema': SCHEMA, 'goal': format_formula(goal, ascii=True),
            'premises': [format_formula(p, ascii=True) for p in premises], 'proof': _encode(root)}
    payload = json.dumps(data, indent=2).encode('utf-8')
    if len(payload) > MAX_BYTES:
        raise FOLProofError('Certificate size limit exceeded')
    with Path(path).open('xb') as file:
        file.write(payload)


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise FOLProofError(f'Duplicate field: {key}')
        result[key] = value
    return result


def _string(value):
    if not isinstance(value, str):
        raise FOLProofError('Expected certificate string')
    return value


def load(path, *, expected_goal=None, expected_premises=None):
    with Path(path).open('rb') as file:
        payload = file.read(MAX_BYTES + 1)
    if len(payload) > MAX_BYTES:
        raise FOLProofError('Certificate size limit exceeded')
    try:
        data = json.loads(payload, object_pairs_hook=_unique)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise FOLProofError('Malformed certificate JSON') from exc
    if (not isinstance(data, dict) or set(data) != {'schema', 'goal', 'premises', 'proof'}
            or data['schema'] != SCHEMA or not isinstance(data['premises'], list)):
        raise FOLProofError('Invalid certificate schema')
    goal = parse_formula(_string(data['goal']))
    premises = tuple(parse_formula(_string(p)) for p in data['premises'])
    if expected_goal is not None and not alpha_equivalent(goal, expected_goal):
        raise FOLProofError('Unexpected goal')
    if expected_premises is not None and (len(premises) != len(expected_premises) or any(
        not alpha_equivalent(a, b) for a, b in zip(premises, expected_premises)
    )):
        raise FOLProofError('Unexpected premises')
    count = 0

    def decode(row, depth):
        nonlocal count
        count += 1
        if count > MAX_NODES or depth > 128:
            raise FOLProofError('Proof resource limit exceeded')
        required = {'formula', 'rule', 'children'}
        allowed = required | {'term', 'template', 'variable'}
        if (not isinstance(row, dict) or not required <= set(row) <= allowed
                or not isinstance(row['children'], list) or len(row['children']) > 3):
            raise FOLProofError('Invalid proof node schema')
        return ProofNode(
            parse_formula(_string(row['formula'])), _string(row['rule']),
            tuple(decode(c, depth + 1) for c in row['children']),
            parse_term(_string(row['term'])) if 'term' in row else None,
            parse_formula(_string(row['template'])) if 'template' in row else None,
            Var(_string(row['variable'])) if 'variable' in row else None,
        )

    root = decode(data['proof'], 0)
    checked = verify(root, premises, goal)
    return root, premises, goal, checked


def render(root):
    lines = []

    def visit(node, depth):
        detail = f' [{node.rule}'
        if node.term is not None:
            detail += f'; {format_term(node.term)}'
        lines.append('  ' * depth + format_formula(node.formula) + detail + ']')
        for child in node.children:
            visit(child, depth + 1)

    visit(root, 0)
    return '\n'.join(lines)
