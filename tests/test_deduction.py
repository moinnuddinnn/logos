from pathlib import Path

import pytest

from logos.logic.semantics import entails
from logos.parser.parser import parse
from logos.proof import Deduction, ProofError, format_proof
from logos.proof.script import load_script


def deduction(*premises):
    return Deduction(map(parse, premises))


@pytest.mark.parametrize(
    ("rule", "premises", "refs", "target", "expected"),
    [
        ("reit", ["P"], [1], None, "P"),
        ("and_intro", ["P", "Q"], [1, 2], None, "P & Q"),
        ("and_left", ["P & Q"], [1], None, "P"),
        ("and_right", ["P & Q"], [1], None, "Q"),
        ("or_left", ["P"], [1], "P | Q", "P | Q"),
        ("or_right", ["Q"], [1], "P | Q", "P | Q"),
        ("imp_elim", ["P -> Q", "P"], [1, 2], None, "Q"),
        ("not_elim", ["P", "!P"], [1, 2], None, "false"),
        ("false_elim", ["false"], [1], "Q", "Q"),
        ("true_intro", [], [], None, "true"),
        ("dne", ["!!P"], [1], None, "P"),
        ("iff_intro", ["P -> Q", "Q -> P"], [1, 2], None, "P <-> Q"),
        ("iff_left", ["P <-> Q"], [1], None, "P -> Q"),
        ("iff_right", ["P <-> Q"], [1], None, "Q -> P"),
    ],
)
def test_rules(rule, premises, refs, target, expected):
    d = deduction(*premises)
    line = d.derive(rule, refs, conclusion=parse(target) if target else None)
    assert line.formula == parse(expected)
    proof = d.finish(parse(expected))
    assert entails(proof.premises, proof.goal).valid
    assert proof.lines[-1] == line


@pytest.mark.parametrize(
    ("rule", "premises", "refs", "target", "error"),
    [
        ("bogus", [], [], None, "Unknown rule"),
        ("and_intro", ["P"], [1], None, "requires 2"),
        ("reit", ["P"], [0], None, "Unknown line"),
        ("reit", ["P"], [2], None, "Unknown line"),
        ("reit", ["P"], [True], None, "Unknown line"),
        ("and_left", ["P"], [1], None, "Expected and"),
        ("or_left", ["P"], [1], None, "requires a target"),
        ("or_right", ["P"], [1], "P | Q", "does not match"),
        ("or_left", ["P"], [1], "P & Q", "Expected or"),
        ("imp_elim", ["P -> Q", "R"], [1, 2], None, "antecedent"),
        ("imp_elim", ["P", "Q"], [1, 2], None, "Expected implies"),
        ("not_elim", ["P", "!Q"], [1, 2], None, "its negation"),
        ("false_elim", ["P"], [1], "Q", "requires false"),
        ("false_elim", ["false"], [1], None, "requires a target"),
        ("dne", ["!P"], [1], None, "two negations"),
        ("dne", ["P"], [1], None, "two negations"),
        ("iff_intro", ["P -> Q", "Q -> R"], [1, 2], None, "opposite implications"),
        ("iff_left", ["P"], [1], None, "Expected iff"),
        ("reit", ["P"], [1], "Q", "Claimed conclusion"),
    ],
)
def test_invalid_rules_are_atomic(rule, premises, refs, target, error):
    d = deduction(*premises)
    before = d.lines
    with pytest.raises(ProofError, match=error):
        d.derive(rule, refs, conclusion=parse(target) if target else None)
    assert d.lines == before
    assert d.scope == ()


def test_nested_discharge():
    d = deduction()
    a = d.assume(parse("P"))
    b = d.assume(parse("Q"))
    assert d.scope == (a.number, b.number)
    d.derive("reit", [a.number])
    d.close()
    d.derive("imp_intro", blocks=[b.number])
    d.close()
    d.derive("imp_intro", blocks=[a.number])
    p = d.finish(parse("P -> (Q -> P)"))
    assert len(p.subproofs) == 2
    assert entails(p.premises, p.goal).valid
    assert "| | P" in format_proof(p)


def test_closed_and_sibling_lines_hidden():
    d = deduction("P")
    a = d.assume(parse("Q"))
    d.close()
    with pytest.raises(ProofError, match="outside the current scope"):
        d.derive("reit", [a.number])
    d.assume(parse("R"))
    with pytest.raises(ProofError, match="outside the current scope"):
        d.derive("reit", [a.number])
    with pytest.raises(ProofError, match="outside its parent scope"):
        d.derive("imp_intro", blocks=[a.number])
    assert d.derive("reit", [1]).formula == parse("P")


def test_close_and_finish_failures():
    d = deduction()
    with pytest.raises(ProofError, match="No open"):
        d.close()
    with pytest.raises(ProofError, match="Final top-level"):
        d.finish(parse("P"))
    d.assume(parse("P"))
    with pytest.raises(ProofError, match="undischarged"):
        d.finish(parse("P"))
    d.assume(parse("Q"))
    d.close()
    with pytest.raises(ProofError, match="own scope"):
        d.close()
    d.derive("reit", [1])
    d.close()
    with pytest.raises(ProofError, match="Final top-level"):
        d.finish(parse("P"))
    with pytest.raises(ProofError, match="Unknown closed"):
        d.derive("imp_intro", blocks=[999])
    with pytest.raises(ProofError, match="outside its parent scope"):
        d.derive("imp_intro", blocks=[2])
    d.derive("imp_intro", blocks=[1])
    with pytest.raises(ProofError, match="Final top-level"):
        d.finish(parse("P"))


def test_negation_requires_false():
    d = deduction()
    d.assume(parse("P"))
    d.close()
    with pytest.raises(ProofError, match="needs a contradiction"):
        d.derive("not_intro", blocks=[1])


def test_cases_reject_mismatches():
    d = deduction("P | Q")
    a = d.assume(parse("P"))
    d.close()
    b = d.assume(parse("Q"))
    d.close()
    with pytest.raises(ProofError, match="distinct"):
        d.derive("or_elim", [1], blocks=[a.number, a.number])
    with pytest.raises(ProofError, match="assumptions"):
        d.derive("or_elim", [1], blocks=[b.number, a.number])
    with pytest.raises(ProofError, match="same conclusion"):
        d.derive("or_elim", [1], blocks=[a.number, b.number])


@pytest.mark.parametrize("path", sorted(Path("examples/proofs").glob("*.json")))
def test_examples_semantically_valid(path):
    proof = load_script(path)
    assert entails(proof.premises, proof.goal).valid
    assert format_proof(proof, ascii=True)
