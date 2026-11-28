"""Independent checker for explicit classical natural deduction certificates.

No calls to the proof builder, semantic evaluator, or proof search.
"""

from dataclasses import dataclass

from logos.logic.ast import Atom, Binary, BinaryOp, Constant, Formula, Not
from logos.proof.deduction import Line, Proof, Subproof

MAX_LINES = 10_000
MAX_DEPTH = 128
MAX_NODES = 10_000


class VerificationError(ValueError):
    """A malformed or logically invalid certificate."""


@dataclass(frozen=True)
class VerificationResult:
    checked_lines: int
    premise_lines: frozenset[int]
    dependencies: tuple[frozenset[int], ...]


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise VerificationError(message)


def validate_formula(formula: Formula) -> None:
    stack = [(formula, 0)]
    count = 0
    while stack:
        node, depth = stack.pop()
        count += 1
        _require(count <= MAX_NODES and depth <= MAX_DEPTH, "Formula exceeds limits")
        if type(node) is Atom:
            name = node.name
            _require(isinstance(name, str) and bool(name) and name not in {"true", "false"}
                     and (name[0].isalpha() or name[0] == "_")
                     and all(c.isalnum() or c == "_" for c in name), "Invalid atom")
        elif type(node) is Constant:
            _require(type(node.value) is bool, "Invalid constant")
        elif type(node) is Not:
            stack.append((node.operand, depth + 1))
        elif type(node) is Binary:
            _require(type(node.op) is BinaryOp, "Invalid operator")
            stack.extend(((node.left, depth + 1), (node.right, depth + 1)))
        else:
            raise VerificationError("Invalid formula node")


def _ids(value: tuple[int, ...]) -> bool:
    return type(value) is tuple and all(type(n) is int and n > 0 for n in value)


def _pair(formula: Formula, op: BinaryOp) -> Binary:
    if not isinstance(formula, Binary) or formula.op != op:
        raise VerificationError(f"Expected {op.name.lower()}")
    return formula


# Deliberately independent of deduction._ARITY and deduction._infer.
_RULES = {
    "reit": (1, 0), "and_intro": (2, 0), "and_left": (1, 0), "and_right": (1, 0),
    "or_left": (1, 0), "or_right": (1, 0), "or_elim": (1, 2), "imp_elim": (2, 0),
    "imp_intro": (0, 1), "not_intro": (0, 1), "not_elim": (2, 0), "false_elim": (1, 0),
    "true_intro": (0, 0), "dne": (1, 0), "iff_intro": (2, 0), "iff_left": (1, 0),
    "iff_right": (1, 0),
}


def _check_rule(rule: str, target: Formula, refs: tuple[Formula, ...],
                blocks: tuple[Subproof, ...]) -> None:
    if rule == "reit":
        valid = target == refs[0]
    elif rule == "and_intro":
        valid = target == Binary(BinaryOp.AND, refs[0], refs[1])
    elif rule in {"and_left", "and_right"}:
        pair = _pair(refs[0], BinaryOp.AND)
        valid = target == (pair.left if rule == "and_left" else pair.right)
    elif rule in {"or_left", "or_right"}:
        pair = _pair(target, BinaryOp.OR)
        valid = refs[0] == (pair.left if rule == "or_left" else pair.right)
    elif rule == "or_elim":
        pair = _pair(refs[0], BinaryOp.OR)
        left, right = blocks
        valid = (left.assumption.number != right.assumption.number
                 and left.assumption.formula == pair.left and right.assumption.formula == pair.right
                 and left.conclusion.formula == target == right.conclusion.formula)
    elif rule == "imp_elim":
        valid = refs[0] == Binary(BinaryOp.IMPLIES, refs[1], target)
    elif rule == "imp_intro":
        block = blocks[0]
        valid = target == Binary(BinaryOp.IMPLIES, block.assumption.formula,
                                 block.conclusion.formula)
    elif rule == "not_intro":
        valid = (target == Not(blocks[0].assumption.formula)
                 and blocks[0].conclusion.formula == Constant(False))
    elif rule == "not_elim":
        valid = target == Constant(False) and refs[1] == Not(refs[0])
    elif rule == "false_elim":
        valid = refs[0] == Constant(False)
    elif rule == "true_intro":
        valid = target == Constant(True)
    elif rule == "dne":
        valid = refs[0] == Not(Not(target))
    elif rule == "iff_intro":
        pair = _pair(target, BinaryOp.IFF)
        valid = refs == (Binary(BinaryOp.IMPLIES, pair.left, pair.right),
                         Binary(BinaryOp.IMPLIES, pair.right, pair.left))
    else:
        pair = _pair(refs[0], BinaryOp.IFF)
        left, right = (pair.left, pair.right) if rule == "iff_left" else (pair.right, pair.left)
        valid = target == Binary(BinaryOp.IMPLIES, left, right)
    _require(valid, f"Invalid application of {rule}")


def verify(proof: Proof, *, expected_goal: Formula | None = None,
           expected_premises: tuple[Formula, ...] | None = None) -> VerificationResult:
    """Check every line and reconstruct scopes, block boundaries and dependencies.

    The caller may pin the theorem statement independently of the certificate.
    Premise IDs are one-based, matching the original proof line numbers.
    """
    _require(type(proof) is Proof and type(proof.lines) is tuple
             and type(proof.premises) is tuple and type(proof.subproofs) is tuple,
             "Malformed proof object")
    _require(0 < len(proof.lines) <= MAX_LINES and len(proof.premises) <= len(proof.lines),
             "Invalid proof length")
    validate_formula(proof.goal)
    for premise in proof.premises:
        validate_formula(premise)
    _require(expected_goal is None or proof.goal == expected_goal, "Unexpected goal")
    _require(expected_premises is None or proof.premises == expected_premises,
             "Unexpected premises")
    seen: dict[int, Line] = {}
    closed: dict[int, Subproof] = {}
    deps: dict[int, frozenset[int]] = {}
    scope: tuple[int, ...] = ()
    for n, line in enumerate(proof.lines, 1):
        try:
            _require(type(line) is Line and type(line.number) is int and line.number == n,
                     "Nonsequential line number")
            validate_formula(line.formula)
            _require(_ids(line.scope) and _ids(line.refs) and _ids(line.blocks)
                     and isinstance(line.rule, str), "Malformed line metadata")
            parent = line.scope[:-1] if line.rule == "assume" else line.scope
            _require(scope[:len(parent)] == parent, "Illegal scope transition")
            while scope != parent:
                last = seen[n - 1]
                _require(last.scope == scope, "Subproof lacks a local final line")
                block = Subproof(seen[scope[-1]], last)
                closed[scope[-1]] = block
                scope = scope[:-1]
            if n <= len(proof.premises):
                _require(line.rule == "premise" and not line.scope and not line.refs
                         and not line.blocks and line.formula == proof.premises[n - 1],
                         "Premise does not match statement")
                dependency = frozenset({n})
            elif line.rule == "assume":
                _require(line.scope == scope + (n,) and not line.refs and not line.blocks,
                         "Invalid assumption scope")
                scope = line.scope
                dependency = frozenset({n})
            else:
                _require(line.rule in _RULES, "Unknown or unauthorized rule")
                _require((len(line.refs), len(line.blocks)) == _RULES[line.rule], "Wrong rule arity")
                referenced = []
                blocks = []
                dependency = frozenset()
                for ref in line.refs:
                    _require(ref in seen and scope[:len(seen[ref].scope)] == seen[ref].scope,
                             "Invisible or forward line reference")
                    referenced.append(seen[ref].formula)
                    dependency |= deps[ref]
                for ref in line.blocks:
                    _require(ref in closed and closed[ref].assumption.scope[:-1] == scope,
                             "Unavailable subproof")
                    block = closed[ref]
                    blocks.append(block)
                    dependency |= deps[block.conclusion.number] - {ref}
                _check_rule(line.rule, line.formula, tuple(referenced), tuple(blocks))
            seen[n] = line
            deps[n] = dependency
        except VerificationError as exc:
            raise VerificationError(f"Line {n}: {exc}") from exc
    final = proof.lines[-1]
    _require(not scope and final.formula == proof.goal, "Final top-level goal not established")
    _require(tuple(closed.values()) == proof.subproofs, "Subproof metadata does not match lines")
    _require(deps[final.number] <= set(range(1, len(proof.premises) + 1)),
             "Undischarged assumption dependency")
    return VerificationResult(len(seen), deps[final.number], tuple(deps.values()))
