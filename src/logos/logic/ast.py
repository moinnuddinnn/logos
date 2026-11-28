"""Immutable syntax trees for propositional logic."""

from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum


class BinaryOp(str, Enum):
    AND = "∧"
    OR = "∨"
    IMPLIES = "→"
    IFF = "↔"


@dataclass(frozen=True)
class Atom:
    name: str


@dataclass(frozen=True)
class Constant:
    value: bool


@dataclass(frozen=True)
class Not:
    operand: "Formula"


@dataclass(frozen=True)
class Binary:
    op: BinaryOp
    left: "Formula"
    right: "Formula"


Formula = Atom | Constant | Not | Binary


def children(formula: Formula) -> tuple[Formula, ...]:
    if isinstance(formula, Not):
        return (formula.operand,)
    if isinstance(formula, Binary):
        return (formula.left, formula.right)
    return ()


def walk(formula: Formula) -> Iterator[Formula]:
    """Yield nodes in preorder, including repeated occurrences."""
    stack = [formula]
    while stack:
        node = stack.pop()
        yield node
        stack.extend(reversed(children(node)))


def atoms(formula: Formula) -> frozenset[str]:
    return frozenset(node.name for node in walk(formula) if isinstance(node, Atom))


def format_formula(formula: Formula, *, ascii: bool = False) -> str:
    """Produce unambiguous, fully parenthesized binary expressions."""
    symbols = {BinaryOp.AND: "&", BinaryOp.OR: "|", BinaryOp.IMPLIES: "->",
               BinaryOp.IFF: "<->"}
    parts = []
    stack: list[Formula | str] = [formula]
    while stack:
        node = stack.pop()
        if isinstance(node, str):
            parts.append(node)
        elif isinstance(node, Atom):
            parts.append(node.name)
        elif isinstance(node, Constant):
            parts.append(("true" if node.value else "false") if ascii else
                         ("⊤" if node.value else "⊥"))
        elif isinstance(node, Not):
            stack.extend((node.operand, "!" if ascii else "¬"))
        elif isinstance(node, Binary):
            op = symbols[node.op] if ascii else node.op.value
            stack.extend((")", node.right, f" {op} ", node.left, "("))
    return "".join(parts)


def format_tree(formula: Formula) -> str:
    """Render an indented preorder tree, independent of terminal fonts."""
    lines = []
    stack = [(formula, 0)]
    while stack:
        node, depth = stack.pop()
        if isinstance(node, Atom):
            label = f"ATOM {node.name}"
        elif isinstance(node, Constant):
            label = "TRUE" if node.value else "FALSE"
        elif isinstance(node, Not):
            label = "NOT"
        else:
            label = node.op.name
        lines.append("  " * depth + label)
        stack.extend((child, depth + 1) for child in reversed(children(node)))
    return "\n".join(lines)
