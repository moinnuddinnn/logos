import math

import pytest

from logos.parser import parse
from logos.proof.deduction import Rule
from logos.search.actions import Trace
from logos.search.prover import SearchError, Status, prove
from logos.verification.kernel import verify


def right_first(state, actions):
    return tuple(float(a.rule == Rule.OR_RIGHT) for a in actions)


@pytest.mark.parametrize('formula', [
    'P | !P', '(P & Q) -> (Q & P)', '((P -> Q) -> P) -> P',
    '!(P & Q) <-> (!P | !Q)', '(P -> Q) & (Q -> R) -> (P -> R)',
])
def test_guided_proof(formula):
    goal = parse(formula)
    result = prove(goal, scorer=right_first)
    assert result.status == Status.PROVED
    verify(result.proof, expected_goal=goal, expected_premises=())


def test_competing_action_order_and_fallback():
    # The preferred right branch is not derivable, so the left branch is still tried.
    trace = Trace()
    result = prove(parse('P | Q'), (parse('P'),), scorer=right_first, trace=trace)
    assert result.status == Status.PROVED
    row = next(r for r in trace.decisions if r['goal'] == '(P | Q)')
    assert row['order'][0] == 1
    assert row['outcomes'][:2] == ['success', 'failed']
    assert row['outcomes'][2] == 'untried'
    assert row['actions'][1]['goals'] == ['Q']
    verify(result.proof)


def test_trace_scope_and_caps():
    trace = Trace()
    prove(parse('(P & Q) -> (Q & P)'), trace=trace)
    assert any(r['scope_depth'] == 1 for r in trace.decisions)
    tiny = Trace(1)
    prove(parse('P | !P'), trace=tiny)
    assert len(tiny.decisions) == 1 and tiny.dropped > 0
    with pytest.raises(ValueError):
        Trace(-1)


@pytest.mark.parametrize('scorer', [lambda s, a: (), lambda s, a: (math.nan,) * len(a)])
def test_bad_scores(scorer):
    with pytest.raises(SearchError, match='scores'):
        prove(parse('P | !P'), scorer=scorer)


def test_work_and_countermodel():
    def forbidden(s, a):
        pytest.fail('Countermodel should bypass neural search')
    assert prove(parse('P -> Q'), scorer=forbidden).status == Status.COUNTERMODEL
    result = prove(parse('P | !P'), scorer=right_first, max_states=20)
    assert result.status == Status.UNKNOWN and result.states <= 20
