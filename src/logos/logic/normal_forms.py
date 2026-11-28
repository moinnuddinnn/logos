"""Classical equivalence, simplification and equivalent normal forms."""

from dataclasses import dataclass
from enum import Enum
from itertools import islice

from logos.logic.ast import Atom, Binary, BinaryOp, Constant, Formula, Not, walk
from logos.logic.semantics import DEFAULT_MAX_ATOMS, entails

DEFAULT_MAX_NODES = 10_000
HARD_MAX_NODES = 100_000


class TransformationError(ValueError):
    """A transformation exceeded its configured resource limit."""


class NormalForm(str, Enum):
    NNF = "nnf"
    CNF = "cnf"
    DNF = "dnf"


@dataclass(frozen=True)
class Equivalence:
    variables: tuple[str, ...]
    examined: int
    countermodel: dict[str, bool] | None

    @property
    def equivalent(self) -> bool:
        return self.countermodel is None


def equivalent(
    left: Formula, right: Formula, *, max_atoms: int = DEFAULT_MAX_ATOMS
) -> Equivalence:
    """Find a valuation on which two formulas disagree, if one exists."""
    result = entails((), Binary(BinaryOp.IFF, left, right), max_atoms=max_atoms)
    return Equivalence(result.variables, result.examined, result.countermodel)


class _Budget:
    def __init__(self, limit: int):
        if (
            not isinstance(limit, int) or isinstance(limit, bool)
            or not 1 <= limit <= HARD_MAX_NODES
        ):
            raise TransformationError(f"max_nodes must be an integer in 1..{HARD_MAX_NODES}")
        self.limit = limit
        self.remaining = limit

    def tick(self):
        self.remaining -= 1
        if self.remaining < 0:
            raise TransformationError(f"Transformation work exceeds node budget {self.limit}")

    def check(self, node: Formula) -> Formula:
        if sum(1 for _ in islice(walk(node), self.limit + 1)) > self.limit:
            raise TransformationError(f"Formula exceeds node budget {self.limit}")
        return node


def _eliminate(node: Formula, budget: _Budget) -> Formula:
    budget.tick()
    if isinstance(node, Not):
        return Not(_eliminate(node.operand, budget))
    if not isinstance(node, Binary):
        return node
    left = _eliminate(node.left, budget)
    right = _eliminate(node.right, budget)
    if node.op == BinaryOp.IMPLIES:
        return Binary(BinaryOp.OR, Not(left), right)
    if node.op == BinaryOp.IFF:
        return Binary(
            BinaryOp.AND, Binary(BinaryOp.OR, Not(left), right),
            Binary(BinaryOp.OR, Not(right), left),
        )
    return Binary(node.op, left, right)


def _nnf(node: Formula, negated: bool, budget: _Budget) -> Formula:
    budget.tick()
    if isinstance(node, Atom):
        return Not(node) if negated else node
    if isinstance(node, Constant):
        return Constant(node.value != negated)
    if isinstance(node, Not):
        return _nnf(node.operand, not negated, budget)
    op = node.op
    if negated:
        op = BinaryOp.OR if op == BinaryOp.AND else BinaryOp.AND
    return Binary(op, _nnf(node.left, negated, budget), _nnf(node.right, negated, budget))


def _distribute(
    left: Formula, right: Formula, outer: BinaryOp, inner: BinaryOp, budget: _Budget
) -> Formula:
    budget.tick()
    if isinstance(left, Binary) and left.op == outer:
        return Binary(
            outer, _distribute(left.left, right, outer, inner, budget),
            _distribute(left.right, right, outer, inner, budget),
        )
    if isinstance(right, Binary) and right.op == outer:
        return Binary(
            outer, _distribute(left, right.left, outer, inner, budget),
            _distribute(left, right.right, outer, inner, budget),
        )
    return Binary(inner, left, right)


def _distributive_form(node: Formula, outer: BinaryOp, budget: _Budget) -> Formula:
    budget.tick()
    if not isinstance(node, Binary):
        return node
    left = _distributive_form(node.left, outer, budget)
    right = _distributive_form(node.right, outer, budget)
    if node.op == outer:
        return Binary(outer, left, right)
    return _distribute(left, right, outer, node.op, budget)


def eliminate_implications(formula: Formula, *, max_nodes: int = DEFAULT_MAX_NODES) -> Formula:
    """Remove implication and biconditional without introducing fresh atoms."""
    budget = _Budget(max_nodes)
    try:
        return budget.check(_eliminate(budget.check(formula), budget))
    except RecursionError as exc:
        raise TransformationError("Formula nesting exceeds transformation capacity") from exc


def normalize(
    formula: Formula, form: NormalForm | str, *, max_nodes: int = DEFAULT_MAX_NODES
) -> Formula:
    """Produce a logically equivalent NNF, CNF or DNF over the original atoms."""
    form = NormalForm(form)
    budget = _Budget(max_nodes)
    try:
        expanded = budget.check(_eliminate(budget.check(formula), budget))
        node = budget.check(_nnf(expanded, False, budget))
        if form == NormalForm.NNF:
            return node
        outer = BinaryOp.AND if form == NormalForm.CNF else BinaryOp.OR
        return budget.check(_distributive_form(node, outer, budget))
    except RecursionError as exc:
        raise TransformationError("Formula nesting exceeds transformation capacity") from exc


def _literal(node: Formula) -> bool:
    return isinstance(node, (Atom, Constant)) or (
        isinstance(node, Not) and isinstance(node.operand, Atom)
    )


def is_normal_form(formula: Formula, form: NormalForm | str) -> bool:
    """Check normal-form shape, treating constants as allowed leaves."""
    form = NormalForm(form)
    if form == NormalForm.NNF:
        return all(
            _literal(node) or isinstance(node, Binary) and node.op in (BinaryOp.AND, BinaryOp.OR)
            for node in walk(formula)
        )
    outer = BinaryOp.AND if form == NormalForm.CNF else BinaryOp.OR
    inner = BinaryOp.OR if outer == BinaryOp.AND else BinaryOp.AND
    stack = [(formula, True)]
    while stack:
        node, allow_outer = stack.pop()
        if _literal(node):
            continue
        if not isinstance(node, Binary):
            return False
        if node.op == outer and allow_outer:
            stack.extend(((node.left, True), (node.right, True)))
        elif node.op == inner:
            stack.extend(((node.left, False), (node.right, False)))
        else:
            return False
    return True


def _negate(node: Formula) -> Formula:
    if isinstance(node, Constant):
        return Constant(not node.value)
    if isinstance(node, Not):
        return node.operand
    return Not(node)


def _simplify(node: Formula, budget: _Budget) -> Formula:
    budget.tick()
    if isinstance(node, Not):
        return _negate(_simplify(node.operand, budget))
    if not isinstance(node, Binary):
        return node
    left, right = _simplify(node.left, budget), _simplify(node.right, budget)
    op = node.op
    if left == right:
        return left if op in (BinaryOp.AND, BinaryOp.OR) else Constant(True)
    if left == _negate(right) or right == _negate(left):
        if op in (BinaryOp.AND, BinaryOp.IFF):
            return Constant(False)
        if op == BinaryOp.OR:
            return Constant(True)
        return right
    if op == BinaryOp.IMPLIES:
        if isinstance(left, Constant):
            return right if left.value else Constant(True)
        if isinstance(right, Constant):
            return Constant(True) if right.value else _negate(left)
    elif isinstance(left, Constant) or isinstance(right, Constant):
        constant, other = (left, right) if isinstance(left, Constant) else (right, left)
        if op == BinaryOp.AND:
            return other if constant.value else Constant(False)
        if op == BinaryOp.OR:
            return Constant(True) if constant.value else other
        if op == BinaryOp.IFF:
            return other if constant.value else _negate(other)
    return Binary(op, left, right)


def simplify(formula: Formula, *, max_nodes: int = DEFAULT_MAX_NODES) -> Formula:
    """Apply local Boolean identities; this is not a complete minimizer."""
    budget = _Budget(max_nodes)
    try:
        return budget.check(_simplify(budget.check(formula), budget))
    except RecursionError as exc:
        raise TransformationError("Formula nesting exceeds transformation capacity") from exc
