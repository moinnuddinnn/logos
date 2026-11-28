"""Episodic proof search: one sampled action per branch, verified terminal reward."""

from dataclasses import dataclass

import numpy as np

from logos.neural.encoding import EncodingError
from logos.neural.rl_policy import action_features
from logos.search.actions import SearchState
from logos.search.prover import (
    SearchResult,
    Status,
    _Limit,
    _materialize,
    _Plan,
    _prepare,
    _Search,
)
from logos.verification.kernel import verify


@dataclass(frozen=True)
class Transition:
    state: np.ndarray
    actions: np.ndarray
    chosen: int


@dataclass(frozen=True)
class Episode:
    result: SearchResult
    transitions: tuple[Transition, ...]

    @property
    def reward(self):
        return float(self.result.status == Status.PROVED)


class _EpisodeSearch(_Search):
    def __init__(self, budget, model, rng, epsilon):
        super().__init__(budget)
        self.model, self.rng, self.epsilon = model, rng, epsilon
        self.transitions = []

    def branch(self, goal, known, depth):
        actions = tuple(self.candidates(goal, known))
        if not actions:
            return None
        state = SearchState(goal, tuple(known), self.scope_depth, depth)
        try:
            base, rows = action_features(state, actions)
        except EncodingError:
            chosen = int(self.rng.integers(len(actions)))
        else:
            p = self.model.probabilities(rows)
            # Epsilon mixture is used for collection; gradients correct its log likelihood.
            p = (1 - self.epsilon) * p + self.epsilon / len(p)
            chosen = int(self.rng.choice(len(actions), p=p))
            self.transitions.append(Transition(base, rows, chosen))
        self.tick()
        return self.apply(actions[chosen], goal, known, depth)


def rollout(goal, premises, model, rng, *, epsilon=0.0, max_depth=12,
            max_states=10000, max_lines=2000, max_atoms=12):
    if not 0 <= epsilon < 1:
        raise ValueError('epsilon must be in [0, 1)')
    premises, valuations, witness = _prepare(
        goal, premises, max_depth, max_states, max_lines, max_atoms)
    if witness is not None:
        return Episode(SearchResult(Status.COUNTERMODEL, None, witness, 0, 0, valuations,
                                    'Semantic countermodel'), ())
    search = _EpisodeSearch(max_states, model, rng, epsilon)
    proof = None
    reason = 'Sampled trajectory did not establish proof'
    try:
        plan = search.solve(goal, {p: _Plan(p) for p in premises}, max_depth)
        if plan is not None:
            candidate = _materialize(plan, premises, max_lines)
            verify(candidate, expected_goal=goal, expected_premises=premises)
            proof = candidate
            reason = 'Independently verified proof'
    except (_Limit, RecursionError) as exc:
        reason = str(exc)
    result = SearchResult(Status.PROVED if proof is not None else Status.UNKNOWN,
                          proof, None, search.states, max_depth, valuations, reason)
    return Episode(result, tuple(search.transitions))
