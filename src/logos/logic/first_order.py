"""Immutable first-order syntax and binding operations (no proof rules)."""

import re
from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum

from logos.logic.ast import BinaryOp


class FOLError(ValueError):
    """Invalid first-order syntax or signature."""


_RESERVED = {"forall", "exists", "true", "false"}


def _name(name: str) -> None:
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z_0-9]*", name):
        raise FOLError(f"Invalid symbol: {name!r}")
    if name in _RESERVED:
        raise FOLError(f"Reserved symbol: {name}")


@dataclass(frozen=True)
class Var:
    name: str

    def __post_init__(self):
        _name(self.name)


@dataclass(frozen=True)
class Fun:
    """A constant is a function with zero arguments."""

    name: str
    args: tuple["Term", ...] = ()

    def __post_init__(self):
        _name(self.name)
        _terms(self.args)


Term = Var | Fun


def _terms(args):
    if not isinstance(args, tuple) or not all(isinstance(t, (Var, Fun)) for t in args):
        raise FOLError("Expected a tuple of terms")


@dataclass(frozen=True)
class Pred:
    name: str
    args: tuple[Term, ...] = ()

    def __post_init__(self):
        _name(self.name)
        _terms(self.args)


@dataclass(frozen=True)
class Eq:
    left: Term
    right: Term

    def __post_init__(self):
        _terms((self.left, self.right))


@dataclass(frozen=True)
class Truth:
    value: bool

    def __post_init__(self):
        if type(self.value) is not bool:
            raise FOLError("Expected Boolean truth constant")


@dataclass(frozen=True)
class Neg:
    operand: "Formula"

    def __post_init__(self):
        _formula(self.operand)


@dataclass(frozen=True)
class Conn:
    op: BinaryOp
    left: "Formula"
    right: "Formula"

    def __post_init__(self):
        if not isinstance(self.op, BinaryOp):
            raise FOLError("Expected a binary connective")
        _formula(self.left)
        _formula(self.right)


class Quantifier(str, Enum):
    FORALL = "forall"
    EXISTS = "exists"


@dataclass(frozen=True)
class Quant:
    kind: Quantifier
    variable: Var
    body: "Formula"

    def __post_init__(self):
        if not isinstance(self.kind, Quantifier) or not isinstance(self.variable, Var):
            raise FOLError("Expected a quantifier and bound variable")
        _formula(self.body)


Formula = Pred | Eq | Truth | Neg | Conn | Quant
Node = Term | Formula


def _formula(node):
    if not isinstance(node, (Pred, Eq, Truth, Neg, Conn, Quant)):
        raise FOLError("Expected a first-order formula")


def children(node: Node) -> tuple[Node, ...]:
    if isinstance(node, (Fun, Pred)):
        return node.args
    if isinstance(node, (Eq, Conn)):
        return (node.left, node.right)
    if isinstance(node, Neg):
        return (node.operand,)
    if isinstance(node, Quant):
        return (node.body,)
    return ()


def walk(node: Node) -> Iterator[Node]:
    stack = [node]
    while stack:
        current = stack.pop()
        yield current
        stack.extend(reversed(children(current)))


def term_variables(term: Term) -> frozenset[str]:
    return frozenset(n.name for n in walk(term) if isinstance(n, Var))


def free_variables(formula: Formula) -> frozenset[str]:
    _formula(formula)
    result = set()
    stack = [(formula, frozenset())]
    while stack:
        node, bound = stack.pop()
        if isinstance(node, Var) and node.name not in bound:
            result.add(node.name)
        if isinstance(node, Quant):
            bound = bound | {node.variable.name}
        stack.extend((child, bound) for child in children(node))
    return frozenset(result)


def bound_variables(formula: Formula) -> frozenset[str]:
    """Names declared by binders, including vacuous quantifiers."""
    return frozenset(n.variable.name for n in walk(formula) if isinstance(n, Quant))


def signature(formula: Formula) -> tuple[dict[str, int], dict[str, int]]:
    """Return predicate and function arities in separate namespaces."""
    _formula(formula)
    predicates: dict[str, int] = {}
    functions: dict[str, int] = {}
    for node in walk(formula):
        if isinstance(node, (Pred, Fun)):
            table = predicates if isinstance(node, Pred) else functions
            arity = len(node.args)
            if table.setdefault(node.name, arity) != arity:
                raise FOLError(f"Inconsistent arity for {node.name}")
    return predicates, functions


def format_term(term: Term, bound: frozenset[str] = frozenset()) -> str:
    if isinstance(term, Var):
        return term.name if term.name in bound else "?" + term.name
    if not term.args:
        # Explicit zero-argument function syntax avoids binder/constant collisions.
        return term.name + "()" if term.name in bound else term.name
    return term.name + "(" + ", ".join(format_term(t, bound) for t in term.args) + ")"


def format_formula(formula: Formula, *, ascii: bool = False) -> str:
    symbols = {BinaryOp.AND: "&", BinaryOp.OR: "|", BinaryOp.IMPLIES: "->", BinaryOp.IFF: "<->"}

    def visit(node, bound):
        if isinstance(node, Pred):
            return node.name + "(" + ", ".join(format_term(t, bound) for t in node.args) + ")"
        if isinstance(node, Eq):
            return f"{format_term(node.left, bound)} = {format_term(node.right, bound)}"
        if isinstance(node, Truth):
            return ("true" if node.value else "false") if ascii else ("⊤" if node.value else "⊥")
        if isinstance(node, Neg):
            return ("!" if ascii else "¬") + visit(node.operand, bound)
        if isinstance(node, Conn):
            op = symbols[node.op] if ascii else node.op.value
            return f"({visit(node.left, bound)} {op} {visit(node.right, bound)})"
        q = node.kind.value if ascii else ("∀" if node.kind == Quantifier.FORALL else "∃")
        name = node.variable.name
        return f"({q} {name}. {visit(node.body, bound | {name})})"

    return visit(formula, frozenset())


def format_tree(formula: Formula) -> str:
    lines = []
    stack = [(formula, 0)]
    while stack:
        node, depth = stack.pop()
        if isinstance(node, Var):
            label = f"VAR {node.name}"
        elif isinstance(node, (Fun, Pred)):
            label = f"{'FUN' if isinstance(node, Fun) else 'PRED'} {node.name}/{len(node.args)}"
        elif isinstance(node, Eq):
            label = "EQUAL"
        elif isinstance(node, Truth):
            label = "TRUE" if node.value else "FALSE"
        elif isinstance(node, Neg):
            label = "NOT"
        elif isinstance(node, Conn):
            label = node.op.name
        else:
            label = f"{node.kind.name} {node.variable.name}"
        lines.append("  " * depth + label)
        stack.extend((child, depth + 1) for child in reversed(children(node)))
    return "\n".join(lines)


def alpha_key(formula: Formula) -> tuple:
    """Use de Bruijn indices for bound occurrences; preserve free names."""

    def visit(node, binders):
        if isinstance(node, Var):
            return ("bound", binders.index(node.name)) if node.name in binders else (
                "free", node.name)
        if isinstance(node, (Fun, Pred)):
            return (type(node).__name__, node.name, tuple(visit(t, binders) for t in node.args))
        if isinstance(node, Eq):
            return ("eq", visit(node.left, binders), visit(node.right, binders))
        if isinstance(node, Truth):
            return ("truth", node.value)
        if isinstance(node, Neg):
            return ("not", visit(node.operand, binders))
        if isinstance(node, Conn):
            return (node.op.value, visit(node.left, binders), visit(node.right, binders))
        return (node.kind.value, visit(node.body, (node.variable.name, *binders)))

    return visit(formula, ())


def alpha_equivalent(left: Formula, right: Formula) -> bool:
    return alpha_key(left) == alpha_key(right)


def substitute_term(term: Term, variable: Var, replacement: Term) -> Term:
    if isinstance(term, Var):
        return replacement if term == variable else term
    return Fun(term.name, tuple(substitute_term(t, variable, replacement) for t in term.args))


def substitute(formula: Formula, variable: Var, replacement: Term) -> Formula:
    """Replace free occurrences only, renaming binders before capture can occur."""
    _formula(formula)
    _terms((variable, replacement))
    if not isinstance(variable, Var):
        raise FOLError("Substitution target must be a variable")
    replacement_names = term_variables(replacement)
    used = set(free_variables(formula) | bound_variables(formula) | replacement_names)
    used.update(n.name for n in walk(formula) if isinstance(n, (Pred, Fun)))
    used.update(n.name for n in walk(replacement) if isinstance(n, Fun))
    used.add(variable.name)

    def fresh(name):
        i = 0
        while f"{name}_{i}" in used:
            i += 1
        result = f"{name}_{i}"
        used.add(result)
        return Var(result)

    def visit(node, target, value):
        if isinstance(node, Pred):
            return Pred(node.name, tuple(substitute_term(t, target, value) for t in node.args))
        if isinstance(node, Eq):
            return Eq(substitute_term(node.left, target, value),
                      substitute_term(node.right, target, value))
        if isinstance(node, Truth):
            return node
        if isinstance(node, Neg):
            return Neg(visit(node.operand, target, value))
        if isinstance(node, Conn):
            return Conn(node.op, visit(node.left, target, value), visit(node.right, target, value))
        if node.variable == target or target.name not in free_variables(node.body):
            return node
        binder, body = node.variable, node.body
        if binder.name in term_variables(value):
            new = fresh(binder.name)
            body = visit(body, binder, new)
            binder = new
        return Quant(node.kind, binder, visit(body, target, value))

    result = visit(formula, variable, replacement)
    signature(result)
    return result


def instantiate(formula: Quant, term: Term) -> Formula:
    """Remove one outer binder and substitute its variable in the body."""
    if not isinstance(formula, Quant):
        raise FOLError("Instantiation requires an outer quantifier")
    return substitute(formula.body, formula.variable, term)
