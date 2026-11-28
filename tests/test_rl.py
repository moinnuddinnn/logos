import numpy as np
import pytest

from logos.neural.rl_policy import (
    ACTION_DIM,
    STATE_DIM,
    ActorCritic,
    action_features,
    policy_loss,
    value_loss,
)
from logos.parser import parse
from logos.proof.deduction import Rule
from logos.search.actions import Action, SearchState
from logos.search.prover import Status, prove
from logos.search.rl_env import rollout
from logos.training.rl import Config, discounted, train
from logos.verification.kernel import verify


def test_action_features_distinguish_sources_and_subgoals():
    p, q, r = map(parse, ('P', 'Q', 'R'))
    a, b = map(parse, ('P -> R', 'Q -> R'))
    state = SearchState(r, (a, b), 0, 3)
    actions = (Action(Rule.IMP_ELIM, (p,), a), Action(Rule.IMP_ELIM, (q,), b))
    base, rows = action_features(state, actions)
    assert base.shape == (STATE_DIM,)
    assert rows.shape == (2, ACTION_DIM)
    assert not np.array_equal(rows[0], rows[1])
    model = ActorCritic(4)
    np.testing.assert_allclose(sum(model(state, actions)), 1)
    assert model(state, ()) == ()


@pytest.mark.parametrize('kind', ['actor', 'critic'])
def test_gradients(kind):
    rng = np.random.default_rng(42)
    model = ActorCritic(4)
    net = getattr(model, kind)
    x = rng.normal(size=(3, net.widths[0]))
    objective = (lambda: policy_loss(net, x, 1, -.7)) if kind == 'actor' else (
        lambda: value_loss(net, x, [.2, .5, 1.]))
    _, grads = objective()
    for j, p in enumerate(net.params):
        for k in [0, p.size - 1]:
            old = p.flat[k]
            p.flat[k] = old + 1e-5
            plus = objective()[0]
            p.flat[k] = old - 1e-5
            minus = objective()[0]
            p.flat[k] = old
            assert grads[j].flat[k] == pytest.approx((plus - minus) / 2e-5, abs=1e-7)


def test_checkpoint(tmp_path):
    model = ActorCritic(4)
    path = tmp_path / 'model.npz'
    model.save(path)
    loaded = ActorCritic.load(path)
    for a, b in zip(model.actor.params + model.critic.params,
                    loaded.actor.params + loaded.critic.params):
        np.testing.assert_array_equal(a, b)
    with pytest.raises(FileExistsError):
        model.save(path)
    with pytest.raises(ValueError):
        ActorCritic.load(tmp_path / 'missing.npz')


def test_rollout_verified_rewards_and_limits():
    model = ActorCritic(4)
    rng = np.random.default_rng(42)
    p = parse('P')
    episode = rollout(p, (p,), model, rng)
    assert episode.reward == 1
    verify(episode.result.proof, expected_goal=p, expected_premises=(p,))
    invalid = rollout(parse('P -> Q'), (), model, rng)
    assert invalid.result.status == Status.COUNTERMODEL
    assert invalid.reward == 0
    exhausted = rollout(parse('P -> P'), (), model, rng, max_depth=0)
    assert exhausted.result.status == Status.UNKNOWN
    assert exhausted.reward == 0
    with pytest.raises(ValueError):
        rollout(p, (), model, rng, epsilon=1)


def test_training_reproducible():
    tasks = [prove(parse(f)).proof for f in ('P -> P', 'Q -> Q', 'P | !P')]
    config = Config(episodes=12, hidden=4, replay_size=8)
    a, report = train(tasks[:2], tasks[2:], config)
    b, other = train(tasks[:2], tasks[2:], config)
    assert report == other
    assert 0 < report['replay_entries'] <= 8
    for x, y in zip(a.actor.params, b.actor.params):
        np.testing.assert_array_equal(x, y)
    assert any(not np.array_equal(x, y) for x, y in zip(
        a.actor.params, ActorCritic(4).actor.params))
    assert discounted(1, 3, .5) == [.25, .5, 1]
    with pytest.raises(ValueError):
        train([], tasks, config)


@pytest.mark.parametrize('kwargs', [{'episodes': 0}, {'gamma': 0}, {'epsilon': 1}, {'lr': -1}])
def test_config_validation(kwargs):
    with pytest.raises(ValueError):
        Config(**kwargs)
