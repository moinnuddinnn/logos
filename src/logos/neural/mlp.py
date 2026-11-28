"""Dense ReLU classifier with explicit NumPy derivatives (no autodiff)."""

import numpy as np


class NeuralError(ValueError):
    """Invalid neural model or training input."""


def softmax(logits):
    shifted = logits - logits.max(axis=1, keepdims=True)
    exp = np.exp(shifted)
    return exp / exp.sum(axis=1, keepdims=True)


class MLP:
    def __init__(self, widths, seed=42):
        self.widths = tuple(widths)
        if (not 2 <= len(self.widths) <= 8 or
                any(type(n) is not int or not 1 <= n <= 4096 for n in self.widths) or
                sum(a * b + b for a, b in zip(self.widths, self.widths[1:])) > 5_000_000 or
                self.widths[-1] < 2):
            raise NeuralError('Invalid network dimensions')
        rng = np.random.default_rng(seed)
        self.params = []
        for i, (a, b) in enumerate(zip(self.widths, self.widths[1:])):
            scale = np.sqrt((2 if i < len(self.widths) - 2 else 1) / a)
            self.params.extend([rng.normal(0, scale, (a, b)), np.zeros(b)])

    @property
    def parameter_count(self):
        return sum(p.size for p in self.params)

    def forward(self, x):
        x = np.asarray(x, dtype=np.float64)
        if x.ndim != 2 or x.shape[1] != self.widths[0] or not len(x):
            raise NeuralError('Invalid input shape')
        if not np.isfinite(x).all():
            raise NeuralError('Non-finite input')
        activations, pre = [x], []
        for i in range(0, len(self.params), 2):
            z = activations[-1] @ self.params[i] + self.params[i + 1]
            pre.append(z)
            activations.append(np.maximum(z, 0) if i + 2 < len(self.params) else z)
        if not np.isfinite(activations[-1]).all():
            raise NeuralError('Non-finite logits')
        return activations, pre

    def predict_proba(self, x):
        return softmax(self.forward(x)[0][-1])

    def loss(self, x, y, *, gradients=False):
        activations, pre = self.forward(x)
        logits = activations[-1]
        y = np.asarray(y)
        if (y.shape != (len(logits),) or y.dtype.kind not in 'iu' or
                np.any(y < 0) or np.any(y >= self.widths[-1])):
            raise NeuralError('Invalid class labels')
        shifted = logits - logits.max(axis=1, keepdims=True)
        loss = float(np.mean(np.log(np.exp(shifted).sum(axis=1)) - shifted[np.arange(len(y)), y]))
        if not gradients:
            return loss
        delta = softmax(logits)
        delta[np.arange(len(y)), y] -= 1
        delta /= len(y)
        grads = [None] * len(self.params)
        for layer in reversed(range(len(pre))):
            j = 2 * layer
            grads[j] = activations[layer].T @ delta
            grads[j + 1] = delta.sum(axis=0)
            if layer:
                delta = (delta @ self.params[j].T) * (pre[layer - 1] > 0)
        return loss, grads


def gradient_check(model, x, y, *, epsilon=1e-5, samples=32, seed=42):
    """Central differences on a deterministic sample of parameters."""
    if not 0 < epsilon < 1 or samples < 1:
        raise NeuralError('Invalid gradient check configuration')
    _, grads = model.loss(x, y, gradients=True)
    rng = np.random.default_rng(seed)
    choices = rng.choice(model.parameter_count, min(samples, model.parameter_count), replace=False)
    offsets = np.cumsum([0, *(p.size for p in model.params)])
    errors = []
    for index in choices:
        j = int(np.searchsorted(offsets[1:], index, side='right'))
        k = int(index - offsets[j])
        p = model.params[j].flat
        original = p[k]
        try:
            p[k] = original + epsilon
            plus = model.loss(x, y)
            p[k] = original - epsilon
            minus = model.loss(x, y)
        finally:
            p[k] = original
        numeric = (plus - minus) / (2 * epsilon)
        exact = grads[j].flat[k]
        errors.append(abs(numeric - exact) / max(1., abs(numeric), abs(exact)))
    return float(max(errors))
