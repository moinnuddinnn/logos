from itertools import product

import pytest

from logos.logic.ast import Atom, Binary, Constant
from logos.logic.semantics import (
    Classification,
    SemanticError,
    analyze,
    entails,
    evaluate,
    truth_table,
)
from logos.parser import parse


@pytest.mark.parametrize("left,right", product((False, True), repeat=2))
@pytest.mark.parametrize("operator", ["&", "|", "->", "<->"])
def test_binary_truth_functions(left, right, operator):
    expected = {"&": left and right, "|": left or right,
                "->": not left or right, "<->": left == right}[operator]
    assert evaluate(parse(f"P {operator} Q"), {"P": left, "Q": right}) is expected


@pytest.mark.parametrize("source,expected", [("true", True), ("false", False), ("!true", False)])
def test_constants(source, expected):
    assert evaluate(parse(source), {}) is expected


def test_evaluation_requires_total_boolean_valuation():
    with pytest.raises(SemanticError, match="Missing valuation"):
        evaluate(parse("false & P"), {})
    with pytest.raises(SemanticError, match="must be bool"):
        evaluate(parse("P"), {"P": 1})
    assert evaluate(parse("!P"), {"P": False, "Q": True})


@pytest.mark.parametrize("source,kind,count", [
    ("P | !P", Classification.TAUTOLOGY, 2),
    ("P & !P", Classification.CONTRADICTION, 0),
    ("P -> Q", Classification.CONTINGENT, 3),
    ("true", Classification.TAUTOLOGY, 1),
    ("false", Classification.CONTRADICTION, 0),
    ("((P -> Q) & P) -> Q", Classification.TAUTOLOGY, 4),
    ("!(P & Q) <-> (!P | !Q)", Classification.TAUTOLOGY, 4),
])
def test_analysis(source, kind, count):
    formula = parse(source)
    result = analyze(formula)
    assert result.classification == kind
    assert result.true_count == count
    assert result.examined == 2 ** len(result.variables)
    assert result.valid == (kind == Classification.TAUTOLOGY)
    assert result.satisfiable == (count > 0)
    if result.model is not None:
        assert evaluate(formula, result.model)
    else:
        assert count == 0
    if result.countermodel is not None:
        assert not evaluate(formula, result.countermodel)
    else:
        assert result.valid


def test_truth_table_order_and_witnesses():
    formula = parse("Q -> P")
    assert list(truth_table(formula)) == [
        ({"P": False, "Q": False}, True),
        ({"P": False, "Q": True}, False),
        ({"P": True, "Q": False}, True),
        ({"P": True, "Q": True}, True),
    ]
    result = analyze(formula)
    assert result.model == {"P": False, "Q": False}
    assert result.countermodel == {"P": False, "Q": True}


def test_empty_valuation_is_a_witness():
    assert analyze(parse("true")).model == {}
    assert analyze(parse("false")).countermodel == {}
    assert list(truth_table(parse("true"))) == [({}, True)]


def test_invalid_formula_objects():
    with pytest.raises(SemanticError, match="Unknown binary operator"):
        evaluate(Binary("invalid", Atom("P"), Constant(True)), {"P": True})
    with pytest.raises(SemanticError, match="Unknown formula node"):
        evaluate(object(), {})


@pytest.mark.parametrize("limit", [-1, 21, 1.5, True])
def test_invalid_limit(limit):
    with pytest.raises(SemanticError, match="max_atoms"):
        analyze(parse("P"), max_atoms=limit)


def test_atom_limit():
    with pytest.raises(SemanticError, match="2 atoms; limit is 1"):
        list(truth_table(parse("P & Q"), max_atoms=1))
    assert analyze(parse("true"), max_atoms=0).valid
    assert analyze(parse("P & Q"), max_atoms=2).examined == 4


def test_entailment_modus_ponens():
    result = entails((parse("P -> Q"), parse("P")), parse("Q"))
    assert result.valid and result.examined == 4 and result.countermodel is None


def test_entailment_invalid_converse():
    premises = (parse("P -> Q"), parse("Q"))
    conclusion = parse("P")
    result = entails(premises, conclusion)
    assert not result.valid and result.examined == 2
    assert result.countermodel == {"P": False, "Q": True}
    assert all(evaluate(p, result.countermodel) for p in premises)
    assert not evaluate(conclusion, result.countermodel)


def test_vacuous_entailment_and_no_premises():
    assert entails((parse("P & !P"),), parse("Q")).valid
    assert entails((), parse("P | !P")).valid
    assert entails((), parse("false")).countermodel == {}
    assert not entails((), parse("false")).valid
    with pytest.raises(SemanticError, match="2 atoms"):
        entails((parse("P"),), parse("Q"), max_atoms=1)


def test_deep_left_associative_formula():
    formula = parse(" & ".join(["P"] * 1500))
    assert evaluate(formula, {"P": True})
