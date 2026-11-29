from dataclasses import FrozenInstanceError

import pytest

from logos.logic.ast import BinaryOp
from logos.logic.first_order import (
    Conn,
    Eq,
    FOLError,
    Fun,
    Neg,
    Pred,
    Quant,
    Quantifier,
    Truth,
    Var,
    alpha_equivalent,
    bound_variables,
    format_formula,
    format_term,
    format_tree,
    free_variables,
    instantiate,
    signature,
    substitute,
    term_variables,
    walk,
)
from logos.parser.first_order import parse_formula, parse_term


@pytest.mark.parametrize("source", [
    "forall x. P(x) -> Q(x)",
    "exists x. forall y. R(x, f(y))",
    "∀x. ∃y. (R(x,y) ∧ ¬(x = y))",
    "(forall x. P(x)) -> exists y. P(y)",
    "P(?x, a, f(b)) | !Q(?y)",
    "forall x. P(x(), x)",
    "true <-> false",
    "(P & Q) | R -> S -> T",
    "forall x. exists x. P(x)",
    "forall x. x",
    "!a = b",
    "P()",
])
def test_round_trip(source):
    node = parse_formula(source)
    assert parse_formula(format_formula(node)) == node
    assert parse_formula(format_formula(node, ascii=True)) == node


def test_terms():
    term = parse_term("f(?x, g(a), b)")
    assert term == Fun("f", (Var("x"), Fun("g", (Fun("a"),)), Fun("b")))
    assert term_variables(term) == {"x"}
    assert parse_term(format_term(term)) == term
    assert parse_term("x") == Fun("x")
    assert parse_term("?x") == Var("x")


def test_binding():
    node = parse_formula("(forall x. R(x, ?y)) & P(?x)")
    assert free_variables(node) == {"x", "y"}
    assert bound_variables(node) == {"x"}
    assert free_variables(parse_formula("forall x. exists y. R(x,y)")) == set()
    assert bound_variables(parse_formula("forall x. true")) == {"x"}


def test_precedence():
    assert parse_formula("P & Q | R -> S -> T") == Conn(
        BinaryOp.IMPLIES,
        Conn(BinaryOp.OR, Conn(BinaryOp.AND, Pred("P"), Pred("Q")), Pred("R")),
        Conn(BinaryOp.IMPLIES, Pred("S"), Pred("T")),
    )
    node = parse_formula("forall x. P(x) -> Q(x)")
    assert isinstance(node, Quant) and isinstance(node.body, Conn)
    assert node.kind == Quantifier.FORALL
    assert parse_formula("!P & Q").left == Neg(Pred("P"))


@pytest.mark.parametrize(("left", "right", "expected"), [
    ("forall x. P(x)", "forall y. P(y)", True),
    ("forall x. exists y. R(x,y)", "forall a. exists b. R(a,b)", True),
    ("forall x. exists x. P(x)", "forall a. exists b. P(b)", True),
    ("forall x. exists y. R(x,y)", "forall a. exists b. R(b,a)", False),
    ("forall x. P(x,?z)", "forall y. P(y,?w)", False),
    ("forall x. P(x)", "exists x. P(x)", False),
    ("forall x. x = a", "forall y. y = a", True),
    ("forall x. P(x())", "forall y. P(y())", False),
    ("true", "false", False),
    ("!P", "!P", True),
    ("P & Q", "Q & P", False),
])
def test_alpha(left, right, expected):
    assert alpha_equivalent(parse_formula(left), parse_formula(right)) is expected


def test_substitution_avoids_capture():
    original = parse_formula("forall y. R(?x,y)")
    result = substitute(original, Var("x"), Var("y"))
    assert format_formula(result, ascii=True) == "(forall y_0. R(?y, y_0))"
    assert free_variables(result) == {"y"}
    assert alpha_equivalent(result, parse_formula("forall z. R(?y,z)"))
    assert free_variables(original) == {"x"}


def test_nested_shadowing_and_freshness():
    original = parse_formula("forall y. (R(?x,y,?y_0) & exists y. S(?x,y))")
    result = substitute(original, Var("x"), Var("y"))
    assert alpha_equivalent(result, parse_formula(
        "forall a. (R(?y,a,?y_0) & exists b. S(?y,b))"))
    assert free_variables(result) == {"y", "y_0"}
    assert substitute(original, Var("y"), Fun("a")) == original
    assert substitute(original, Var("unused"), Fun("a")) == original


def test_substitution_across_terms_and_connectives():
    original = parse_formula("!(f(?x) = a) | (P(?x) & true)")
    result = substitute(original, Var("x"), Fun("b"))
    assert result == parse_formula("!(f(b) = a) | (P(b) & true)")
    assert free_variables(result) == set()
    with pytest.raises(FOLError, match="arity"):
        substitute(parse_formula("P(?x, f(a))"), Var("x"), Fun("f"))


def test_instantiation():
    assert instantiate(parse_formula("forall x. P(f(x))"), Fun("a")) == parse_formula("P(f(a))")
    result = instantiate(parse_formula("exists x. forall y. R(x,y)"), Var("y"))
    assert alpha_equivalent(result, parse_formula("forall z. R(?y,z)"))
    with pytest.raises(FOLError, match="outer quantifier"):
        instantiate(Pred("P"), Fun("a"))


def test_signature_and_tree():
    node = parse_formula("forall x. R(f(x), a) & P(x)")
    assert signature(node) == ({"R": 2, "P": 1}, {"f": 1, "a": 0})
    assert "FORALL x" in format_tree(node)
    assert "FUN f/1" in format_tree(node)
    assert "VAR x" in format_tree(node)
    assert len(tuple(walk(node))) == 8
    assert "EQUAL" in format_tree(Eq(Fun("a"), Fun("b")))
    assert "FALSE" in format_tree(Truth(False))
    assert "TRUE" in format_tree(Truth(True))
    assert "NOT" in format_tree(Neg(Pred("P")))


@pytest.mark.parametrize("source", [
    "", "P(", "forall x P(x)", "exists . P(a)", "P(a) Q(a)", "P(@)",
    "P(a) & P(a,b)", "P(f) & Q(f(a))", "?x", "P(a,)", "a = b = c",
    "forall true. P(a)", "forall x. (P(x)", "P(1.5)", "P ->", "P(?true)",
])
def test_invalid(source):
    with pytest.raises(FOLError):
        parse_formula(source)


def test_limits():
    with pytest.raises(FOLError, match="token limit"):
        parse_formula("!" * 1025 + "P")
    with pytest.raises(FOLError, match="nesting limit"):
        parse_formula("(" * 80 + "P" + ")" * 80)
    with pytest.raises(FOLError, match="depth limit"):
        parse_formula(" & ".join(["P"] * 80))
    with pytest.raises(FOLError):
        parse_term("a b")


def test_immutability_and_types():
    with pytest.raises(FrozenInstanceError):
        Var("x").name = "y"
    for build in (lambda: Var("bad name"), lambda: Fun("true"), lambda: Fun("f", []),
                  lambda: Eq(Pred("P"), Fun("a")), lambda: Truth(1),
                  lambda: Neg(Fun("a")), lambda: Conn("&", Pred("P"), Pred("Q")),
                  lambda: Quant(Quantifier.FORALL, Fun("a"), Pred("P")),
                  lambda: substitute(Pred("P"), Fun("a"), Fun("b"))):
        with pytest.raises(FOLError):
            build()
