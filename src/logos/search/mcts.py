"""Monte Carlo search over complete trajectories of natural-deduction decisions.

Each rollout replays a partial decision history, including every AND-subgoal.
Only an independently verified complete proof gives a positive reward.
"""

from dataclasses import dataclass, field
from math import isfinite, log, sqrt
from random import Random

from logos.search.actions import Action, SearchState
from logos.search.prover import (
    DEFAULT_MAX_ATOMS,
    DEFAULT_MAX_DEPTH,
    DEFAULT_MAX_LINES,
    DEFAULT_MAX_STATES,
    SearchError,
    SearchResult,
    Status,
    _bounded,
    _Limit,
    _materialize,
    _Plan,
    _prepare,
    _Search,
)
from logos.verification.kernel import verify


@dataclass
class Edge:
    action: Action
    prior: float
    visits: int = 0
    reward: float = 0.0
    child: 'Node | None' = None

    @property
    def value(self):
        return self.reward / self.visits if self.visits else 0.0


@dataclass
class Node:
    edges: list[Edge] = field(default_factory=list)
    visits: int = 0
    reward: float = 0.0


def priors(state, actions, scorer):
    scores = tuple(scorer(state, actions)) if scorer is not None else (1.0,) * len(actions)
    if len(scores) != len(actions) or any(not isfinite(s) or s < 0 for s in scores):
        raise SearchError('MCTS priors must be finite nonnegative scores for every action')
    # Scale before normalization to avoid overflow; a floor preserves exploration.
    scale = max(scores, default=0.0)
    weights = [s / scale if scale else 1.0 for s in scores]
    total = sum(weights)
    return tuple(0.75 * w / total + 0.25 / len(weights) for w in weights)


def select(node, strategy, exploration):
    if strategy == 'uct':
        for edge in node.edges:
            if not edge.visits:
                return edge
        return max(node.edges, key=lambda e: e.value + exploration * sqrt(
            log(max(1, node.visits)) / e.visits))
    unvisited = [edge for edge in node.edges if not edge.visits]
    if unvisited:
        return max(unvisited, key=lambda e: e.prior)
    return max(node.edges, key=lambda e: e.value + exploration * e.prior * sqrt(
        max(1, node.visits)) / (1 + e.visits))


class _Rollouts(_Search):
    def __init__(self, budget, scorer, strategy, exploration, seed):
        super().__init__(budget, scorer)
        self.strategy = strategy
        self.exploration = exploration
        self.random = Random(seed)
        self.root = Node()
        self.nodes = 1
        self.path = []
        self.cursor = self.root

    def begin(self):
        self.path = []
        self.cursor = self.root

    def branch(self, goal, known, depth):
        actions = tuple(self.candidates(goal, known))
        if not actions:
            return None
        state = SearchState(goal, tuple(known), self.scope_depth, depth)
        node = self.cursor
        if node is None:
            weights = priors(state, actions, self.scorer)
            action = self.random.choices(actions, weights=weights, k=1)[0]
        else:
            if not node.edges:
                weights = priors(state, actions, self.scorer)
                node.edges = [Edge(a, p) for a, p in zip(actions, weights)]
            elif tuple(e.action for e in node.edges) != actions:
                raise SearchError('Non-deterministic action enumeration during replay')
            edge = select(node, self.strategy, self.exploration)
            self.path.append((node, edge))
            if edge.child is None:
                edge.child = Node()
                self.nodes += 1
                self.cursor = None  # One new edge per rollout; simulate the rest.
            else:
                self.cursor = edge.child
            action = edge.action
        self.tick()
        return self.apply(action, goal, known, depth)

    def backup(self, reward):
        if not self.path:
            self.root.visits += 1
            self.root.reward += reward
        for node, edge in self.path:
            node.visits += 1
            node.reward += reward
            edge.visits += 1
            edge.reward += reward


@dataclass(frozen=True)
class MCTSResult:
    result: SearchResult
    simulations: int
    nodes: int
    root_actions: tuple[dict, ...]
    interrupted: bool


def prove_mcts(goal, premises=(), *, scorer=None, strategy='puct', simulations=256,
               exploration=1.4, seed=42, max_depth=DEFAULT_MAX_DEPTH,
               max_states=DEFAULT_MAX_STATES, max_lines=DEFAULT_MAX_LINES,
               max_atoms=DEFAULT_MAX_ATOMS):
    """Bounded UCT/PUCT, with shared work budget and independent proof checking."""
    if strategy not in ('uct', 'puct'):
        raise SearchError('MCTS strategy must be uct or puct')
    _bounded('simulations', simulations, 1, 10000)
    _bounded('seed', seed, 0, 2**32 - 1)
    if not isfinite(exploration) or not 0 < exploration <= 100:
        raise SearchError('exploration must be finite and in (0, 100]')
    if strategy == 'uct' and scorer is not None:
        raise SearchError('UCT uses uniform rollouts; use PUCT for a neural prior')
    premises, valuations, countermodel = _prepare(
        goal, premises, max_depth, max_states, max_lines, max_atoms)
    if countermodel is not None:
        result = SearchResult(Status.COUNTERMODEL, None, countermodel, 0, 0, valuations,
                              'Countermodel found by classical semantics')
        return MCTSResult(result, 0, 0, (), False)
    search = _Rollouts(max_states, scorer, strategy, exploration, seed)
    known = {p: _Plan(p) for p in premises}
    completed = 0
    proof = None
    interrupted = False
    reason = 'Simulation budget exhausted'
    try:
        for _ in range(simulations):
            search.begin()
            plan = search.solve(goal, known, max_depth)
            if plan is not None:
                candidate = _materialize(plan, premises, max_lines)
                verify(candidate, expected_goal=goal, expected_premises=premises)
                proof = candidate
            search.backup(float(proof is not None))
            completed += 1
            if proof is not None:
                reason = 'Independently verified proof'
                break
            if not search.root.edges:
                reason = 'No search actions at root within depth limit'
                break
    except (_Limit, RecursionError) as exc:
        interrupted = True
        reason = str(exc)
    result = SearchResult(Status.PROVED if proof is not None else Status.UNKNOWN,
                          proof, None, search.states, max_depth, valuations, reason)
    rows = tuple({'action': e.action.document(), 'prior': e.prior, 'visits': e.visits,
                  'value': e.value} for e in search.root.edges)
    return MCTSResult(result, completed, search.nodes, rows, interrupted)
