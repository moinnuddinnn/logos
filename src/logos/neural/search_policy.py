"""Transfer a local rule classifier to action ordering without pruning."""

from logos.neural.encoding import LABEL_IDS, EncodingError, State
from logos.neural.prediction import RulePredictor


class NeuralPolicy:
    def __init__(self, model):
        self.predictor = RulePredictor(model)
        self.calls = 0
        self.fallbacks = 0

    def __call__(self, state, actions):
        self.calls += 1
        # No completed subproofs exist at this backward-search decision point.
        try:
            probabilities = self.predictor.probabilities([
                State(state.goal, state.context, (), state.scope_depth)
            ])[0]
        except EncodingError:
            self.fallbacks += 1
            return (0.0,) * len(actions)
        return tuple(float(probabilities[LABEL_IDS[a.rule.value]]) for a in actions)
