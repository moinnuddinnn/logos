"""Classical propositional semantics using Boolean valuations."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass
from enum import Enum
from itertools import product

from logos.logic.ast import Atom, Binary, BinaryOp, Constant, Formula, Not, atoms, children

DEFAULT_MAX_ATOMS = 12
HARD_MAX_ATOMS = 20


class SemanticError(ValueError):
    """Invalid valuation or requested enumeration exceeds the configured limit."""


class Classification(str, Enum):
    TAUTOLOGY = "TAUTOLOGY"
    CONTRADICTION = "CONTRADICTION"
    CONTINGENT = "CONTINGENT"


@dataclass(frozen=True)
class Analysis:
    variables: tuple[str, ...]
    examined: int
    true_count: int
    model: dict[str, bool] | None
    countermodel: dict[str, bool] | None

    @property
    def classification(self) -> Classification:
        if self.true_count == self.examined:
            return Classification.TAUTOLOGY
        if self.true_count == 0:
            return Classification.CONTRADICTION
        return Classification.CONTINGENT

    @property
    def valid(self) -> bool:
        return self.true_count == self.examined

    @property
    def satisfiable(self) -> bool:
        return self.true_count > 0


@dataclass(frozen=True)
class Entailment:
    variables: tuple[str, ...]
    examined: int
    countermodel: dict[str, bool] | None

    @property
    def valid(self) -> bool:
        return self.countermodel is None


def _compile(formula: Formula) -> tuple[Formula, ...]:
    """Compile the tree to postfix order without recursion."""
    result = []
    stack = [(formula, False)]
    while stack:
        node, visited = stack.pop()
        if visited:
            result.append(node)
        else:
            stack.append((node, True))
            stack.extend((child, False) for child in reversed(children(node)))
    return tuple(result)


def _execute(program: tuple[Formula, ...], valuation: Mapping[str, bool]) -> bool:
    stack: list[bool] = []
    for node in program:
        if isinstance(node, Atom):
            stack.append(valuation[node.name])
        elif isinstance(node, Constant):
            stack.append(node.value)
        elif isinstance(node, Not):
            stack.append(not stack.pop())
        elif isinstance(node, Binary):
            right, left = stack.pop(), stack.pop()
            if node.op == BinaryOp.AND:
                stack.append(left and right)
            elif node.op == BinaryOp.OR:
                stack.append(left or right)
            elif node.op == BinaryOp.IMPLIES:
                stack.append(not left or right)
            elif node.op == BinaryOp.IFF:
                stack.append(left == right)
            else:
                raise SemanticError(f"Unknown binary operator: {node.op!r}")
        else:
            raise SemanticError(f"Unknown formula node: {node!r}")
    return stack[0]


def evaluate(formula: Formula, valuation: Mapping[str, bool]) -> bool:
    """Evaluate a formula; every occurring atom requires a Boolean assignment."""
    for name in sorted(atoms(formula)):
        if name not in valuation:
            raise SemanticError(f"Missing valuation for atom {name!r}")
        if not isinstance(valuation[name], bool):
            raise SemanticError(f"Valuation for atom {name!r} must be bool")
    return _execute(_compile(formula), valuation)


def _variables(formulas: tuple[Formula, ...], max_atoms: int) -> tuple[str, ...]:
    if not isinstance(max_atoms, int) or isinstance(max_atoms, bool):
        raise SemanticError("max_atoms must be an integer")
    if not 0 <= max_atoms <= HARD_MAX_ATOMS:
        raise SemanticError(f"max_atoms must be between 0 and {HARD_MAX_ATOMS}")
    names = tuple(sorted({name for formula in formulas for name in atoms(formula)}))
    if len(names) > max_atoms:
        raise SemanticError(f"Formula set has {len(names)} atoms; limit is {max_atoms}")
    return names


def _valuations(names: tuple[str, ...]) -> Iterator[dict[str, bool]]:
    for values in product((False, True), repeat=len(names)):
        yield dict(zip(names, values, strict=True))


def truth_table(
    formula: Formula, *, max_atoms: int = DEFAULT_MAX_ATOMS
) -> Iterator[tuple[dict[str, bool], bool]]:
    """Stream valuations in sorted-atom, false-before-true order."""
    names = _variables((formula,), max_atoms)
    program = _compile(formula)
    for valuation in _valuations(names):
        yield valuation, _execute(program, valuation)


def analyze(formula: Formula, *, max_atoms: int = DEFAULT_MAX_ATOMS) -> Analysis:
    """Enumerate all valuations, keeping counts and the first witnesses."""
    names = _variables((formula,), max_atoms)
    model = countermodel = None
    count = examined = 0
    for valuation, value in truth_table(formula, max_atoms=max_atoms):
        examined += 1
        if value:
            count += 1
            if model is None:
                model = valuation
        elif countermodel is None:
            countermodel = valuation
    return Analysis(names, examined, count, model, countermodel)


def entails(
    premises: tuple[Formula, ...], conclusion: Formula, *, max_atoms: int = DEFAULT_MAX_ATOMS
) -> Entailment:
    """Find a valuation satisfying all premises and falsifying the conclusion."""
    formulas = (*premises, conclusion)
    names = _variables(formulas, max_atoms)
    programs = tuple(_compile(formula) for formula in formulas)
    examined = 0
    for valuation in _valuations(names):
        examined += 1
        if all(_execute(p, valuation) for p in programs[:-1]) and not _execute(
            programs[-1], valuation
        ):
            return Entailment(names, examined, valuation)
    return Entailment(names, examined, None)
