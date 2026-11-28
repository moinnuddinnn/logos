"""Bounded, exact-state inference memoization for a fixed, deterministic policy."""
from functools import lru_cache


class CachedPolicy:
    """Cache scores, not proofs. Create a new instance after any weight update."""

    def __init__(self, scorer, capacity=4096):
        if type(capacity) is not int or not 0 <= capacity <= 65536:
            raise ValueError('Invalid cache capacity')
        self._scores = lru_cache(maxsize=capacity)(scorer)

    def __call__(self, state, actions):
        return self._scores(state, actions)

    def statistics(self):
        info = self._scores.cache_info()
        return {'hits': info.hits, 'misses': info.misses, 'entries': info.currsize,
                'capacity': info.maxsize}
