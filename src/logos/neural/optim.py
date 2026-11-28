"""Explicit SGD and bias-corrected Adam updates."""

import numpy as np

from logos.neural.mlp import NeuralError


class Optimizer:
    def __init__(self, params, *, name='adam', lr=0.001):
        if name not in ('adam', 'sgd') or not np.isfinite(lr) or not 0 < lr <= 1:
            raise NeuralError('Invalid optimizer or learning rate')
        self.name, self.lr = name, lr
        self.t = 0
        self.m = [np.zeros_like(p) for p in params]
        self.v = [np.zeros_like(p) for p in params]

    def step(self, params, grads):
        if len(params) != len(grads) or len(params) != len(self.m) or any(
            p.shape != g.shape or p.shape != m.shape or not np.isfinite(g).all()
            for p, g, m in zip(params, grads, self.m)
        ):
            raise NeuralError('Invalid gradients')
        self.t += 1
        for i, (p, g) in enumerate(zip(params, grads)):
            if self.name == 'sgd':
                p -= self.lr * g
            else:
                self.m[i] = .9 * self.m[i] + .1 * g
                self.v[i] = .999 * self.v[i] + .001 * g * g
                m = self.m[i] / (1 - .9 ** self.t)
                v = self.v[i] / (1 - .999 ** self.t)
                p -= self.lr * m / (np.sqrt(v) + 1e-8)
