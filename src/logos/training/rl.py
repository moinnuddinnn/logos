"""On-policy Monte Carlo policy gradients and replay-based value fitting."""

from collections import deque
from dataclasses import asdict, dataclass

import numpy as np

from logos.datasets.storage import load_audited_dataset
from logos.neural.optim import Optimizer
from logos.neural.rl_policy import ActorCritic, policy_loss, value_loss
from logos.search.rl_env import rollout
from logos.verification.certificate import from_document


@dataclass(frozen=True)
class Config:
    episodes: int = 500
    hidden: int = 32
    lr: float = .001
    gamma: float = .99
    epsilon: float = .2
    replay_size: int = 4096
    batch_size: int = 32
    seed: int = 42

    def __post_init__(self):
        for name, low, high in (('episodes', 1, 20000), ('hidden', 1, 256),
                                ('replay_size', 1, 50000), ('batch_size', 1, 1024),
                                ('seed', 0, 2**32 - 1)):
            if type(getattr(self, name)) is not int or not low <= getattr(self, name) <= high:
                raise ValueError(f'Invalid {name}')
        if not 0 < self.gamma <= 1 or not 0 <= self.epsilon < 1 or not 0 < self.lr <= 1:
            raise ValueError('Invalid gamma, epsilon or learning rate')


def problems(path, split, count=None):
    rows, _ = load_audited_dataset(path)
    chosen = [r for r in rows if r['split'] == split]
    if count is not None:
        if not 1 <= count <= 5000:
            raise ValueError('count must be between 1 and 5000')
        chosen = chosen[:count]
    if not chosen:
        raise ValueError(f'Empty {split} partition')
    return [from_document(r['certificate']) for r in chosen]


def discounted(reward, steps, gamma):
    return [reward * gamma ** (steps - i - 1) for i in range(steps)]


def evaluate(model, tasks, *, seed=42, **limits):
    rng = np.random.default_rng(seed)
    runs = [rollout(p.goal, p.premises, model,
                    np.random.default_rng(int(rng.integers(2**32))), **limits) for p in tasks]
    solved = sum(e.reward for e in runs)
    return {'problems': len(runs), 'solved': int(solved), 'success_rate': solved / len(runs),
            'work': sum(e.result.states for e in runs)}


def train(tasks, validation, config=Config(), **limits):
    if not tasks or not validation:
        raise ValueError('Training and validation tasks required')
    model = ActorCritic(config.hidden, config.seed)
    rng = np.random.default_rng(config.seed)
    actor_opt = Optimizer(model.actor.params, lr=config.lr)
    value_opt = Optimizer(model.critic.params, lr=config.lr)
    replay = deque(maxlen=config.replay_size)
    before = evaluate(model, validation, seed=config.seed, **limits)
    history = []
    for i in range(config.episodes):
        task = tasks[int(rng.integers(len(tasks)))]
        epsilon = config.epsilon * (1 - i / config.episodes)
        episode = rollout(task.goal, task.premises, model, rng, epsilon=epsilon, **limits)
        transitions = episode.transitions
        returns = discounted(episode.reward, len(transitions), config.gamma)
        policy_objective = None
        critic_loss = None
        if transitions:
            states = np.stack([t.state for t in transitions])
            advantages = np.asarray(returns) - model.value(states)
            accum = [np.zeros_like(p) for p in model.actor.params]
            policy_objective = 0.0
            # All actor gradients are calculated before changing the behavior policy.
            for j, (t, advantage) in enumerate(zip(transitions, advantages)):
                p = model.probabilities(t.actions)[t.chosen]
                mixture = (1 - epsilon) * p + epsilon / len(t.actions)
                weight = (1 - epsilon) * p / mixture if mixture else 0.0
                loss, grads = policy_loss(model.actor, t.actions, t.chosen,
                                          float(advantage * weight * config.gamma ** j))
                policy_objective += loss
                for a, g in zip(accum, grads):
                    a += g
                replay.append((t.state, returns[j]))
            actor_opt.step(model.actor.params, accum)
        if replay:
            indices = rng.choice(len(replay), min(config.batch_size, len(replay)), replace=False)
            batch = [replay[int(j)] for j in indices]
            critic_loss, grads = value_loss(model.critic, np.stack([s for s, _ in batch]),
                                            [v for _, v in batch])
            value_opt.step(model.critic.params, grads)
        history.append({'episode': i + 1, 'reward': episode.reward, 'work': episode.result.states,
                        'decisions': len(transitions), 'epsilon': epsilon,
                        'policy_surrogate': policy_objective, 'value_loss': critic_loss})
    after = evaluate(model, validation, seed=config.seed, **limits)
    return model, {'config': asdict(config), 'limits': limits, 'before': before, 'after': after,
                   'replay_entries': len(replay), 'history': history}
