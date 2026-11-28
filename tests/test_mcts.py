import math

import pytest

from logos.parser import parse
from logos.proof.deduction import Rule
from logos.search.actions import Action, SearchState
from logos.search.mcts import Edge, Node, priors, prove_mcts, select
from logos.search.prover import SearchError, Status
from logos.verification.kernel import verify


@pytest.mark.parametrize('strategy', ['uct', 'puct'])
@pytest.mark.parametrize('formula', ['P -> P', '(P & Q) -> (Q & P)', 'P | !P',
                                     '((P -> Q) -> P) -> P', '!(P & Q) <-> (!P | !Q)'])
def test_verified_theorems(strategy, formula):
    goal = parse(formula)
    run = prove_mcts(goal, strategy=strategy)
    assert run.result.status == Status.PROVED
    verify(run.result.proof, expected_goal=goal, expected_premises=())
    assert sum(r['visits'] for r in run.root_actions) == run.simulations
    assert sum(r['visits'] * r['value'] for r in run.root_actions) == pytest.approx(1)


def test_multiple_subgoals_and_cases():
    premises = tuple(map(parse, ('P | Q', 'P -> R', 'Q -> R')))
    goal = parse('R & R')
    run = prove_mcts(goal, premises, simulations=512)
    assert run.result.status == Status.PROVED
    verify(run.result.proof, expected_goal=goal, expected_premises=premises)


def test_countermodel():
    run = prove_mcts(parse('P -> Q'))
    assert run.result.status == Status.COUNTERMODEL
    assert run.result.countermodel == {'P': True, 'Q': False}
    assert run.simulations == run.nodes == 0 and not run.root_actions


def test_limits_and_reproducibility():
    goal = parse('P | !P')
    first = prove_mcts(goal, simulations=1)
    second = prove_mcts(goal, simulations=1)
    assert first == second
    assert first.result.status == Status.UNKNOWN
    assert first.simulations == 1 and first.result.proof is None
    assert prove_mcts(goal, max_depth=0).result.status == Status.UNKNOWN
    interrupted = prove_mcts(goal, max_states=1)
    assert interrupted.interrupted and interrupted.simulations == 0
    assert interrupted.result.states == 1 and interrupted.result.proof is None
    lines = prove_mcts(parse('P -> P'), max_lines=1)
    assert lines.interrupted and lines.result.status == Status.UNKNOWN


def test_forward_only_proof():
    premises = tuple(map(parse, ('P', 'P -> Q')))
    run = prove_mcts(parse('Q'), premises)
    assert run.result.status == Status.PROVED
    assert run.simulations == 1 and not run.root_actions


def test_priors_and_selection():
    p, q = parse('P'), parse('Q')
    state = SearchState(parse('P | Q'), (), 0, 2)
    actions = (Action(Rule.OR_LEFT, (p,)), Action(Rule.OR_RIGHT, (q,)))
    weights = priors(state, actions, lambda *_: (0., 2.))
    assert sum(weights) == pytest.approx(1) and 0 < weights[0] < weights[1]
    assert priors(state, actions, lambda *_: (0., 0.)) == (0.5, 0.5)
    node = Node([Edge(a, w) for a, w in zip(actions, weights)])
    assert select(node, 'uct', 1.4) is node.edges[0]
    assert select(node, 'puct', 1.4) is node.edges[1]
    node.edges[0].visits = node.edges[1].visits = 1
    node.edges[0].reward = 1
    node.visits = 2
    assert select(node, 'uct', 1.4) is node.edges[0]
    for bad in [(1,), (math.nan, 1), (-1, 2)]:
        with pytest.raises(SearchError):
            priors(state, actions, lambda *_, bad=bad: bad)


@pytest.mark.parametrize('options', [{'strategy': 'bad'}, {'simulations': 0}, {'seed': -1},
                                     {'exploration': float('inf')}, {'exploration': 0},
                                     {'strategy': 'uct', 'scorer': lambda *_: ()}])
def test_bad_configuration(options):
    with pytest.raises(SearchError):
        prove_mcts(parse('P'), **options)


def test_policy_favors_reductio():
    def policy(state, actions):
        return tuple(float(a.rule == Rule.DNE) for a in actions)

    run = prove_mcts(parse('P | !P'), scorer=policy, simulations=128)
    assert run.result.status == Status.PROVED
    assert run.root_actions[-1]['prior'] > run.root_actions[0]['prior']


def test_verification_must_finish(monkeypatch):
    from logos.search import mcts

    def fail(*args, **kwargs):
        raise RecursionError('verification interrupted')

    monkeypatch.setattr(mcts, 'verify', fail)
    run = prove_mcts(parse('P -> P'))
    assert run.result.status == Status.UNKNOWN and run.result.proof is None
    assert run.interrupted
