from itertools import product

import pytest

from logos.logic.ast import Atom, Binary, BinaryOp, Not, atoms, format_formula, walk
from logos.logic.normal_forms import (
    NormalForm,
    TransformationError,
    eliminate_implications,
    equivalent,
    is_normal_form,
    normalize,
    simplify,
)
from logos.logic.semantics import SemanticError, evaluate
from logos.parser.parser import parse


@pytest.mark.parametrize("source", [
    "P", "true", "!false", "!!P", "P -> Q", "P <-> Q", "!(P <-> Q)",
    "!(P & (Q | R))", "(P & Q) | (R & S)", "(P | Q) & (R | S)",
    "(P <-> Q) -> (!R | S)", "!(P -> (Q <-> R))", "(P & false) | !P",
])
@pytest.mark.parametrize("form", list(NormalForm))
def test_normalization_preserves_truth_and_shape(source, form):
    original = parse(source)
    result = normalize(original, form)
    assert is_normal_form(result, form)
    assert atoms(result) <= atoms(original)
    assert equivalent(original, result).equivalent
    assert normalize(result, form) == result


@pytest.mark.parametrize("source, expected", [
    ("P -> Q", "!P | Q"), ("P <-> Q", "(!P | Q) & (!Q | P)"),
    ("!(P -> Q)", "!(!P | Q)"), ("P & Q", "P & Q"),
])
def test_elimination(source, expected):
    original = parse(source)
    result = eliminate_implications(original)
    assert result == parse(expected)
    assert equivalent(original, result).equivalent
    assert all(
        not isinstance(node, Binary) or node.op in (BinaryOp.AND, BinaryOp.OR)
        for node in walk(result)
    )


@pytest.mark.parametrize("source, expected", [
    ("!!P", "P"), ("!true", "false"), ("P & P", "P"), ("P | P", "P"),
    ("P -> P", "true"), ("P <-> P", "true"), ("P & !P", "false"),
    ("!P | P", "true"), ("P <-> !P", "false"), ("P -> !P", "!P"),
    ("true -> P", "P"), ("false -> P", "true"), ("P -> true", "true"),
    ("P -> false", "!P"), ("true & P", "P"), ("P & false", "false"),
    ("false | P", "P"), ("P | true", "true"), ("true <-> P", "P"),
    ("P <-> false", "!P"), ("P & Q", "P & Q"), ("P -> Q", "P -> Q"),
    ("(P & true) | (Q & false)", "P"), ("true -> false", "false"),
])
def test_simplification(source, expected):
    original = parse(source)
    result = simplify(original)
    assert result == parse(expected)
    assert equivalent(original, result).equivalent


def test_exact_distributive_forms():
    assert normalize(parse("P | (Q & R)"), "cnf") == parse("(P | Q) & (P | R)")
    assert normalize(parse("P & (Q | R)"), "dnf") == parse("(P & Q) | (P & R)")
    assert normalize(parse("!(P | Q)"), "nnf") == parse("!P & !Q")


@pytest.mark.parametrize("form, source", [
    ("nnf", "P -> Q"), ("nnf", "!(P & Q)"), ("nnf", "!true"),
    ("cnf", "P | (Q & R)"), ("dnf", "P & (Q | R)"),
    ("cnf", "!true"), ("dnf", "P <-> Q"),
])
def test_shape_rejection(form, source):
    assert not is_normal_form(parse(source), form)


def test_equivalence_countermodel():
    left, right = parse("P -> Q"), parse("Q -> P")
    result = equivalent(left, right)
    assert not result.equivalent
    assert result.variables == ("P", "Q")
    assert result.countermodel == {"P": False, "Q": True}
    assert evaluate(left, result.countermodel) != evaluate(right, result.countermodel)
    assert equivalent(parse("true"), parse("false")).countermodel == {}
    with pytest.raises(SemanticError):
        equivalent(left, right, max_atoms=1)


@pytest.mark.parametrize("limit", [0, -1, True, 100_001, 2.5])
def test_invalid_budget(limit):
    with pytest.raises(TransformationError, match="max_nodes"):
        normalize(parse("P"), "cnf", max_nodes=limit)


def test_expansion_and_work_limits():
    with pytest.raises(TransformationError, match="budget"):
        eliminate_implications(parse("P <-> Q"), max_nodes=3)
    with pytest.raises(TransformationError, match="budget"):
        normalize(parse("P | (Q & R)"), "cnf", max_nodes=10)
    with pytest.raises(TransformationError, match="budget"):
        simplify(parse("P & Q"), max_nodes=2)
    source = " | ".join(f"(P{i} & Q{i})" for i in range(12))
    with pytest.raises(TransformationError, match="budget"):
        normalize(parse(source), "cnf", max_nodes=500)


def test_deep_transformations_fail_cleanly():
    node = Atom("P")
    for _ in range(2000):
        node = Not(node)
    for transform in (eliminate_implications, simplify):
        with pytest.raises(TransformationError, match="nesting"):
            transform(node)
    with pytest.raises(TransformationError, match="nesting"):
        normalize(node, "nnf")


def test_exhaustive_small_formulas():
    leaves = [parse(s) for s in ("P", "Q", "!P", "!Q", "true", "false")]
    for left, right, op in product(leaves, leaves, BinaryOp):
        formula = Binary(op, left, right)
        for candidate in (simplify(formula), *(normalize(formula, f) for f in NormalForm)):
            assert equivalent(formula, candidate).equivalent, format_formula(formula)
