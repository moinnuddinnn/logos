import pytest

from logos.neural.applicability import applicable_rules
from logos.neural.encoding import State
from logos.parser.parser import parse
from logos.proof.deduction import Deduction


def state(goal, context=(), blocks=()):
    return State(parse(goal), tuple(map(parse, context)),
                 tuple((parse(h), parse(r)) for h, r in blocks))


@pytest.mark.parametrize('rule,goal,context,blocks', [
    ('reit', 'P', ('P',), ()),
    ('and_intro', 'P & Q', ('P', 'Q'), ()),
    ('and_left', 'P', ('P & Q',), ()),
    ('and_right', 'Q', ('P & Q',), ()),
    ('or_left', 'P | Q', ('P',), ()),
    ('or_right', 'P | Q', ('Q',), ()),
    ('or_elim', 'R', ('P | Q',), (('P', 'R'), ('Q', 'R'))),
    ('imp_elim', 'Q', ('P -> Q', 'P'), ()),
    ('imp_intro', 'P -> Q', (), (('P', 'Q'),)),
    ('not_intro', '!P', (), (('P', 'false'),)),
    ('not_elim', 'false', ('P', '!P'), ()),
    ('false_elim', 'Q', ('false',), ()),
    ('true_intro', 'true', (), ()),
    ('dne', 'P', ('!!P',), ()),
    ('iff_intro', 'P <-> Q', ('P -> Q', 'Q -> P'), ()),
    ('iff_left', 'P -> Q', ('P <-> Q',), ()),
    ('iff_right', 'Q -> P', ('P <-> Q',), ()),
])
def test_each_rule(rule, goal, context, blocks):
    assert rule in applicable_rules(state(goal, context, blocks))


@pytest.mark.parametrize('goal,context,blocks', [
    ('Q', ('P -> Q',), ()),
    ('P & Q', ('P',), ()),
    ('P -> Q', (), (('Q', 'P'),)),
    ('!P', (), (('P', 'Q'),)),
    ('R', ('P | Q',), (('P', 'R'), ('Q', 'S'))),
    ('R', ('P | P',), (('P', 'R'),)),
    ('P -> Q', ('Q <-> R',), ()),
    ('P <-> Q', ('P -> Q',), ()),
])
def test_unavailable(goal, context, blocks):
    assert applicable_rules(state(goal, context, blocks)) == ()


def test_distinct_identical_blocks():
    assert applicable_rules(state('R', ('P | P',), (('P', 'R'), ('P', 'R')))) == ('or_elim',)


def test_multiple_candidates_and_order():
    assert applicable_rules(state('P', ('P', 'P & Q', '!!P', 'false'))) == (
        'reit', 'and_left', 'false_elim', 'dne')


def test_simple_witness_matches_deduction_builder():
    s = state('Q', ('P -> Q', 'P'))
    d = Deduction(s.context)
    for rule in applicable_rules(s):
        assert d.derive(rule, (1, 2), conclusion=s.goal).formula == s.goal
