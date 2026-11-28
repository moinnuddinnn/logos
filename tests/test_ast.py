from dataclasses import FrozenInstanceError

import pytest

from logos.logic import (
    Atom,
    Binary,
    BinaryOp,
    Constant,
    Not,
    atoms,
    children,
    format_formula,
    format_tree,
    walk,
)


def test_immutable_structural_equality():
    p = Atom("P")
    assert p == Atom("P")
    assert hash(p) == hash(Atom("P"))
    with pytest.raises(FrozenInstanceError):
        p.name = "Q"


def test_walk_and_children():
    p, q = Atom("P"), Atom("Q")
    node = Binary(BinaryOp.AND, p, Not(q))
    assert children(p) == ()
    assert children(node) == (p, Not(q))
    assert list(walk(node)) == [node, p, Not(q), q]
    assert atoms(node) == {"P", "Q"}
    assert atoms(Binary(BinaryOp.OR, p, p)) == {"P"}
    assert atoms(Constant(True)) == set()


def test_formatting_and_tree():
    node = Binary(BinaryOp.IMPLIES, Not(Atom("P")), Constant(False))
    assert format_formula(node) == "(¬P → ⊥)"
    assert format_formula(node, ascii=True) == "(!P -> false)"
    assert format_tree(node) == "IMPLIES\n  NOT\n    ATOM P\n  FALSE"
    assert format_tree(Constant(True)) == "TRUE"
    assert format_formula(Constant(True)) == "⊤"
    assert format_formula(Constant(True), ascii=True) == "true"


def test_deep_walk_and_format():
    node = Atom("P")
    for _ in range(1500):
        node = Not(node)
    assert atoms(node) == {"P"}
    assert format_formula(node) == "¬" * 1500 + "P"
