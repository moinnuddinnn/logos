"""Action-specific policy and value networks, with explicit NumPy gradients."""

import json
from pathlib import Path

import numpy as np

from logos.neural.encoding import FEATURE_NAMES, LABEL_IDS, LABELS, EncodingError, State, encode
from logos.neural.mlp import MLP, NeuralError, softmax

STATE_DIM = len(FEATURE_NAMES) + 1
ACTION_DIM = STATE_DIM + len(FEATURE_NAMES) + len(LABELS) + 4
SCHEMA = 'logos-rl-v1'


def state_features(state):
    features = encode(State(state.goal, state.context, (), state.scope_depth)).features
    return np.log1p(np.asarray((*features, state.remaining_depth), dtype=float))


def action_features(state, actions):
    base = state_features(state)
    rows = []
    for action in actions:
        # Keep goal/context atom slots consistent with the base representation.
        pairs = tuple((action.assumptions[i] if i < len(action.assumptions) else state.goal, g)
                      for i, g in enumerate(action.goals))
        extra = encode(State(state.goal, state.context, pairs, state.scope_depth)).features
        onehot = np.zeros(len(LABELS))
        onehot[LABEL_IDS[action.rule.value]] = 1
        source_index = (state.context.index(action.source) + 1
                        if action.source in state.context else 0)
        flags = [len(action.goals), len(action.assumptions), source_index,
                 sum(g in state.context for g in action.goals)]
        rows.append(np.concatenate((base, np.log1p(extra), onehot, np.log1p(flags))))
    return base, np.asarray(rows, dtype=float).reshape(-1, ACTION_DIM)


def backward(model, activations, pre, delta):
    grads = [None] * len(model.params)
    for layer in reversed(range(len(pre))):
        j = 2 * layer
        grads[j] = activations[layer].T @ delta
        grads[j + 1] = delta.sum(axis=0)
        if layer:
            delta = (delta @ model.params[j].T) * (pre[layer - 1] > 0)
    return grads


def policy_loss(model, rows, chosen, advantage):
    acts, pre = model.forward(rows)
    scores = acts[-1][:, 1] - acts[-1][:, 0]
    shifted = scores - scores.max()
    log_probs = shifted - np.log(np.exp(shifted).sum())
    loss = -float(advantage * log_probs[chosen])
    delta = np.exp(log_probs)
    delta[chosen] -= 1
    delta *= advantage
    return loss, backward(model, acts, pre, np.column_stack((-delta, delta)))


def value_loss(model, states, targets):
    acts, pre = model.forward(states)
    logits = acts[-1]
    targets = np.asarray(targets, dtype=float)
    if targets.shape != (len(logits),) or not np.all((targets >= 0) & (targets <= 1)):
        raise NeuralError('Invalid value targets')
    shifted = logits - logits.max(axis=1, keepdims=True)
    log_probs = shifted - np.log(np.exp(shifted).sum(axis=1, keepdims=True))
    expected = np.column_stack((1 - targets, targets))
    loss = -float(np.mean(np.sum(expected * log_probs, axis=1)))
    return loss, backward(model, acts, pre, (softmax(logits) - expected) / len(logits))


class ActorCritic:
    def __init__(self, hidden=32, seed=42):
        if type(hidden) is not int or not 1 <= hidden <= 256:
            raise NeuralError('hidden must be between 1 and 256')
        self.hidden = hidden
        self.actor = MLP((ACTION_DIM, hidden, 2), seed=seed)
        self.critic = MLP((STATE_DIM, hidden, 2), seed=seed + 1)

    def probabilities(self, rows):
        logits = self.actor.forward(rows)[0][-1]
        return softmax((logits[:, 1] - logits[:, 0])[None, :])[0]

    def value(self, states):
        return self.critic.predict_proba(states)[:, 1]

    def __call__(self, state, actions):
        if not actions:
            return ()
        try:
            _, rows = action_features(state, actions)
        except EncodingError:
            return (1.0,) * len(actions)
        return tuple(float(p) for p in self.probabilities(rows))

    def save(self, path):
        metadata = json.dumps({'schema': SCHEMA, 'hidden': self.hidden,
                               'state_dim': STATE_DIM, 'action_dim': ACTION_DIM,
                               'labels': LABELS, 'features': FEATURE_NAMES})
        arrays = {f'{name}{i}': p for name, model in (('a', self.actor), ('v', self.critic))
                  for i, p in enumerate(model.params)}
        with Path(path).open('xb') as stream:
            np.savez_compressed(stream, metadata=metadata, **arrays)

    @classmethod
    def load(cls, path):
        try:
            with np.load(path, allow_pickle=False) as data:
                meta = json.loads(str(data['metadata'].item()))
                if (meta['schema'] != SCHEMA or meta['state_dim'] != STATE_DIM
                        or meta['action_dim'] != ACTION_DIM or tuple(meta['labels']) != LABELS
                        or tuple(meta['features']) != FEATURE_NAMES):
                    raise NeuralError('Incompatible RL checkpoint')
                model = cls(meta['hidden'])
                for name, net in (('a', model.actor), ('v', model.critic)):
                    for i, p in enumerate(net.params):
                        saved = data[f'{name}{i}']
                        if saved.shape != p.shape or saved.dtype.kind != 'f' or not np.isfinite(saved).all():
                            raise NeuralError('Invalid RL checkpoint weights')
                        p[:] = saved
                return model
        except (KeyError, TypeError, OSError, ValueError) as exc:
            raise NeuralError(f'Cannot load RL checkpoint: {exc}') from exc
