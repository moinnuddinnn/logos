"""Load a trained ANN once and rank local inference-rule candidates."""

from dataclasses import dataclass

import numpy as np

from logos.neural.applicability import applicable_rules
from logos.neural.encoding import LABELS, State, encode
from logos.neural.mlp import NeuralError
from logos.training.ann import load_model


@dataclass(frozen=True)
class Prediction:
    rule: str
    probability: float
    applicable: bool


class RulePredictor:
    def __init__(self, path):
        self.model, self.mean, self.scale, self.majority = load_model(path)

    def probabilities(self, states):
        features = [encode(state).features for state in states]
        if not features:
            raise NeuralError('Cannot predict an empty batch')
        x = np.asarray(features, dtype=np.float64)
        return self.model.predict_proba((x - self.mean) / self.scale)

    def predict(self, state: State, *, top_k: int = 5, applicable_only: bool = False):
        if type(top_k) is not int or not 1 <= top_k <= len(LABELS):
            raise NeuralError(f'top_k must be between 1 and {len(LABELS)}')
        p = self.probabilities([state])[0]
        allowed = set(applicable_rules(state))
        order = np.argsort(-p, kind='stable')
        return tuple(
            Prediction(LABELS[i], float(p[i]), LABELS[i] in allowed)
            for i in order if not applicable_only or LABELS[i] in allowed
        )[:top_k]
