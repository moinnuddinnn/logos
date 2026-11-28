from dataclasses import replace
from pathlib import Path

import pytest

from logos.logic.ast import Atom, Binary, Constant, Not
from logos.logic.semantics import entails
from logos.parser.parser import parse
from logos.proof.deduction import Deduction, Line, Proof, Subproof
from logos.proof.script import load_script
from logos.verification.kernel import VerificationError, validate_formula, verify


@pytest.mark.parametrize(
    ('rule', 'premises', 'refs', 'goal'),
    [
        ('reit', ['P'], [1], 'P'),
        ('and_intro', ['P', 'Q'], [1, 2], 'P & Q'),
        ('and_left', ['P & Q'], [1], 'P'),
        ('and_right', ['P & Q'], [1], 'Q'),
        ('or_left', ['P'], [1], 'P | Q'),
        ('or_right', ['Q'], [1], 'P | Q'),
        ('imp_elim', ['P -> Q', 'P'], [1, 2], 'Q'),
        ('not_elim', ['P', '!P'], [1, 2], 'false'),
        ('false_elim', ['false'], [1], 'Q'),
        ('true_intro', [], [], 'true'),
        ('dne', ['!!P'], [1], 'P'),
        ('iff_intro', ['P -> Q', 'Q -> P'], [1, 2], 'P <-> Q'),
        ('iff_left', ['P <-> Q'], [1], 'P -> Q'),
        ('iff_right', ['P <-> Q'], [1], 'Q -> P'),
    ],
)
def test_independent_rules(rule, premises, refs, goal):
    builder = Deduction(map(parse, premises))
    builder.derive(rule, refs, conclusion=parse(goal))
    proof = builder.finish(parse(goal))
    result = verify(proof)
    assert result.checked_lines == len(proof.lines)
    assert result.premise_lines == frozenset(refs)
    assert entails(proof.premises, proof.goal).valid
    if rule != 'false_elim':  # Explosion permits any well-formed target.
        forged = replace(proof, goal=Atom('Forged'),
                         lines=proof.lines[:-1] + (replace(proof.lines[-1],
                                                           formula=Atom('Forged')),))
        with pytest.raises(VerificationError):
            verify(forged)


@pytest.mark.parametrize('path', sorted(Path('examples/proofs').glob('*.json')))
def test_example_proofs(path, monkeypatch):
    proof = load_script(path)

    def forbidden(*args, **kwargs):
        raise AssertionError('Checker must not call the builder or its inference engine')

    monkeypatch.setattr('logos.proof.deduction._infer', forbidden)
    monkeypatch.setattr(Deduction, 'derive', forbidden)
    assert verify(proof).checked_lines == len(proof.lines)


def test_nested_discharge_and_unused_premise():
    d = Deduction([parse('R')])
    a = d.assume(parse('P'))
    b = d.assume(parse('Q'))
    d.derive('reit', [a.number])
    d.close()
    d.derive('imp_intro', blocks=[b.number])
    d.close()
    d.derive('imp_intro', blocks=[a.number])
    proof = d.finish(parse('P -> (Q -> P)'))
    result = verify(proof)
    assert result.dependencies == tuple(map(frozenset, [{1}, {2}, {3}, {2}, {2}, set()]))
    assert not result.premise_lines
    with pytest.raises(VerificationError, match='Unexpected premises'):
        verify(proof, expected_premises=())
    with pytest.raises(VerificationError, match='Unexpected goal'):
        verify(proof, expected_goal=parse('Q'))


def identity():
    return load_script('examples/proofs/identity.json')


def cases():
    return load_script('examples/proofs/cases.json')


@pytest.mark.parametrize('changes', [
    {'number': 3}, {'number': True}, {'refs': (1,)}, {'scope': (1,)},
    {'scope': (2,)}, {'blocks': (2,)}, {'blocks': (True,)}, {'blocks': ()},
    {'rule': 'premise'}, {'rule': 'oracle'}, {'formula': Atom('Q')},
    {'refs': []}, {'blocks': [1]},
])
def test_tampered_identity(changes):
    p = identity()
    with pytest.raises(VerificationError):
        verify(replace(p, lines=(p.lines[0], replace(p.lines[1], **changes))))


@pytest.mark.parametrize('changes', [
    {'refs': (8,)}, {'refs': (4,)}, {'blocks': (4, 4)}, {'blocks': (6, 4)},
    {'blocks': (4, 5)}, {'formula': Atom('S')}, {'scope': (4,)},
])
def test_tampered_cases(changes):
    p = cases()
    with pytest.raises(VerificationError):
        verify(replace(p, lines=p.lines[:-1] + (replace(p.lines[-1], **changes),)))


def test_forged_block_metadata():
    p = identity()
    for blocks in [(), (Subproof(p.lines[0], p.lines[1]),), p.subproofs * 2]:
        with pytest.raises(VerificationError, match='Subproof metadata'):
            verify(replace(p, subproofs=blocks))


def test_assumption_escape_and_forward_reference():
    p = identity()
    for ref in (1, 2):
        forged = replace(p, goal=Atom('P'), lines=(p.lines[0], Line(2, Atom('P'), 'reit', (),
                                                                 (ref,))))
        with pytest.raises(VerificationError, match='Invisible or forward'):
            verify(forged)


def test_scope_reentry():
    p = identity()
    forged = replace(p, lines=p.lines + (Line(3, Atom('P'), 'reit', (1,), (1,)),))
    with pytest.raises(VerificationError, match='Illegal scope transition'):
        verify(forged)


def test_missing_local_conclusion():
    lines = (Line(1, Atom('P'), 'assume', (1,)), Line(2, Atom('Q'), 'assume', (1, 2)),
             Line(3, Constant(True), 'true_intro', ()))
    with pytest.raises(VerificationError, match='local final line'):
        verify(Proof((), Constant(True), lines, ()))


def test_open_assumption_not_theorem():
    with pytest.raises(VerificationError, match='Final top-level'):
        verify(Proof((), Atom('P'), (Line(1, Atom('P'), 'assume', (1,)),), ()))


def test_premise_injection_and_relabeling():
    p = cases()
    with pytest.raises(VerificationError, match='Premise does not match'):
        verify(replace(p, premises=(Atom('X'), *p.premises[1:])))
    with pytest.raises(VerificationError, match='unauthorized rule'):
        verify(replace(p, premises=()))


@pytest.mark.parametrize('formula', [Atom(''), Atom('true'), Atom('x y'), Atom('1P'),
                                     Constant(1), Binary('&', Atom('P'), Atom('Q')), 1])
def test_invalid_formula_objects(formula):
    with pytest.raises(VerificationError):
        validate_formula(formula)


def test_formula_depth_limit():
    formula = Atom('P')
    for _ in range(130):
        formula = Not(formula)
    with pytest.raises(VerificationError, match='limits'):
        validate_formula(formula)


def test_bad_proof_shape():
    p = identity()
    for bad in (None, replace(p, lines=[]), replace(p, lines=())):
        with pytest.raises(VerificationError):
            verify(bad)
