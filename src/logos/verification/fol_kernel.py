"""First-order natural deduction proof-tree checker, independent of search."""
from dataclasses import dataclass

from logos.logic.ast import BinaryOp
from logos.logic.first_order import (
    Conn,
    Eq,
    FOLError,
    Formula,
    Fun,
    Neg,
    Quant,
    Quantifier,
    Term,
    Truth,
    Var,
    alpha_equivalent,
    format_formula,
    instantiate,
    signature,
    substitute,
    walk,
)


class FOLProofError(FOLError):
    """Invalid first-order proof certificate."""


@dataclass(frozen=True)
class ProofNode:
    formula: Formula
    rule: str
    children: tuple['ProofNode', ...] = ()
    term: Term | None = None
    template: Formula | None = None
    variable: Var | None = None


def same(a, b):
    return alpha_equivalent(a, b)


def connective(f, op):
    return isinstance(f, Conn) and f.op == op


def quantified(f, kind):
    return isinstance(f, Quant) and f.kind == kind


def has_symbol(formula, name):
    return any(isinstance(n, Fun) and n.name == name for n in walk(formula))


def fresh_parameter(term, formulas):
    return (isinstance(term, Fun) and not term.args
            and not any(has_symbol(f, term.name) for f in formulas))


def check_signature(formulas, terms=()):
    tables = ({}, {})
    for formula in formulas:
        for table, incoming in zip(tables, signature(formula)):
            for name, arity in incoming.items():
                if table.setdefault(name, arity) != arity:
                    raise FOLProofError(f"Inconsistent arity for {name}")
    for term in terms:
        for node in walk(term):
            if isinstance(node, Fun) and tables[1].setdefault(node.name, len(node.args)) != len(node.args):
                raise FOLProofError(f"Inconsistent arity for {node.name}")


_ARITIES = {
    'hyp': 0, 'true_intro': 0, 'eq_refl': 0, 'and_intro': 2, 'and_left': 1,
    'and_right': 1, 'or_left': 1, 'or_right': 1, 'or_elim': 3, 'imp_intro': 1,
    'imp_elim': 2, 'not_intro': 1, 'not_elim': 2, 'false_elim': 1, 'dne': 1,
    'iff_intro': 2, 'iff_left': 1, 'iff_right': 1, 'forall_elim': 1,
    'forall_intro': 1, 'exists_intro': 1, 'exists_elim': 2, 'eq_sym': 1,
    'eq_trans': 2, 'eq_subst': 2,
}
_TERM_RULES = {'forall_elim', 'forall_intro', 'exists_intro', 'exists_elim'}


def verify(root: ProofNode, premises: tuple[Formula, ...], goal: Formula,
           *, max_nodes: int = 10000) -> int:
    """Check every node under its lexical assumptions and bind the claimed sequent."""
    if not same(root.formula, goal):
        raise FOLProofError('Unexpected goal')
    count = 0
    all_formulas = [goal, *premises]
    all_terms = []

    def visit(node, context, depth):
        nonlocal count
        count += 1
        if count > max_nodes or depth > 128:
            raise FOLProofError('Proof resource limit exceeded')
        f, r, kids = node.formula, node.rule, node.children
        all_formulas.append(f)
        if r not in _ARITIES or len(kids) != _ARITIES[r]:
            raise FOLProofError(f'Unknown rule or wrong arity: {r}')
        if (node.term is not None) != (r in _TERM_RULES):
            raise FOLProofError(f'Unexpected or missing term: {r}')
        if (node.template is not None) != (r == 'eq_subst') or (node.variable is not None) != (r == 'eq_subst'):
            raise FOLProofError(f'Unexpected or missing equality template: {r}')
        if node.term is not None:
            all_terms.append(node.term)
        if node.template is not None:
            all_formulas.append(node.template)
        a = kids[0].formula if kids else None
        b = kids[1].formula if len(kids) > 1 else None
        contexts = [context] * len(kids)
        ok = False
        if r == 'hyp':
            ok = any(same(f, p) for p in context)
        elif r == 'true_intro':
            ok = f == Truth(True)
        elif r == 'eq_refl':
            ok = isinstance(f, Eq) and f.left == f.right
        elif r == 'and_intro':
            ok = connective(f, BinaryOp.AND) and same(f.left, a) and same(f.right, b)
        elif r in {'and_left', 'and_right'}:
            ok = connective(a, BinaryOp.AND) and same(f, a.left if r == 'and_left' else a.right)
        elif r in {'or_left', 'or_right'}:
            ok = connective(f, BinaryOp.OR) and same(a, f.left if r == 'or_left' else f.right)
        elif r == 'or_elim':
            ok = connective(a, BinaryOp.OR) and same(f, b) and same(f, kids[2].formula)
            if ok:
                contexts = [context, (*context, a.left), (*context, a.right)]
        elif r == 'imp_intro':
            ok = connective(f, BinaryOp.IMPLIES) and same(f.right, a)
            if ok:
                contexts = [(*context, f.left)]
        elif r == 'imp_elim':
            ok = connective(a, BinaryOp.IMPLIES) and same(a.left, b) and same(a.right, f)
        elif r == 'not_intro':
            ok = isinstance(f, Neg) and a == Truth(False)
            if ok:
                contexts = [(*context, f.operand)]
        elif r == 'not_elim':
            ok = f == Truth(False) and isinstance(a, Neg) and same(a.operand, b)
        elif r == 'false_elim':
            ok = a == Truth(False)
        elif r == 'dne':
            ok = isinstance(a, Neg) and isinstance(a.operand, Neg) and same(a.operand.operand, f)
        elif r == 'iff_intro':
            ok = (connective(f, BinaryOp.IFF) and same(a, Conn(BinaryOp.IMPLIES, f.left, f.right))
                  and same(b, Conn(BinaryOp.IMPLIES, f.right, f.left)))
        elif r in {'iff_left', 'iff_right'}:
            ok = connective(a, BinaryOp.IFF) and same(f, Conn(BinaryOp.IMPLIES, *(
                (a.left, a.right) if r == 'iff_left' else (a.right, a.left))))
        elif r == 'forall_elim':
            ok = quantified(a, Quantifier.FORALL) and same(f, instantiate(a, node.term))
        elif r == 'forall_intro':
            ok = (quantified(f, Quantifier.FORALL) and fresh_parameter(node.term, (*context, f))
                  and same(a, instantiate(f, node.term)))
        elif r == 'exists_intro':
            ok = quantified(f, Quantifier.EXISTS) and same(a, instantiate(f, node.term))
        elif r == 'exists_elim':
            ok = (quantified(a, Quantifier.EXISTS) and same(b, f)
                  and fresh_parameter(node.term, (*context, a, f)))
            if ok:
                contexts = [context, (*context, instantiate(a, node.term))]
        elif r == 'eq_sym':
            ok = isinstance(a, Eq) and f == Eq(a.right, a.left)
        elif r == 'eq_trans':
            ok = isinstance(a, Eq) and isinstance(b, Eq) and a.right == b.left and f == Eq(a.left, b.right)
        elif r == 'eq_subst':
            ok = (isinstance(a, Eq) and same(b, substitute(node.template, node.variable, a.left))
                  and same(f, substitute(node.template, node.variable, a.right)))
        if not ok:
            raise FOLProofError(f'Invalid {r}: {format_formula(f)}')
        for child, child_context in zip(kids, contexts):
            visit(child, child_context, depth + 1)

    visit(root, premises, 0)
    check_signature(all_formulas, all_terms)
    return count
