"""Bounded goal-directed classical natural deduction search.

Search builds immutable plans; only a checked certificate is returned as a proof.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum
from math import isfinite

from logos.logic.ast import Binary, BinaryOp, Constant, Formula, Not, atoms, children, walk
from logos.logic.semantics import entails
from logos.proof.deduction import Deduction, Proof, Rule
from logos.search.actions import Action, Scorer, SearchState, Trace
from logos.verification.kernel import MAX_LINES, VerificationError, validate_formula, verify

DEFAULT_MAX_DEPTH = 12
DEFAULT_MAX_STATES = 50_000
DEFAULT_MAX_LINES = 2_000
DEFAULT_MAX_ATOMS = 12
_FALSE = Constant(False)
_TRUE = Constant(True)


class SearchError(ValueError):
    """Invalid search configuration or input."""


class _Limit(Exception):
    """A configured resource limit was reached."""


class Status(str, Enum):
    PROVED = "PROVED"
    COUNTERMODEL = "COUNTERMODEL"
    UNKNOWN = "UNKNOWN"


@dataclass(frozen=True)
class SearchResult:
    status: Status
    proof: Proof | None
    countermodel: dict[str, bool] | None
    states: int
    depth: int
    valuations: int
    reason: str


@dataclass(frozen=True, eq=False)
class _Plan:
    formula: Formula
    rule: Rule | None = None
    refs: tuple["_Plan", ...] = ()
    blocks: tuple[tuple[Formula, "_Plan"], ...] = ()


class _Search:
    def __init__(self, budget: int, scorer=None, trace=None):
        self.budget = budget
        self.scorer = scorer
        self.trace = trace
        self.scope_depth = 0
        self.states = 0
        self.active: set[tuple[frozenset[Formula], Formula]] = set()

    def tick(self):
        if self.states >= self.budget:
            raise _Limit("Search work budget exhausted")
        self.states += 1

    def saturate(self, context: dict[Formula, _Plan]) -> dict[Formula, _Plan]:
        """Forward-chain elimination rules to a fixed point without branching."""
        known = context.copy()
        while True:
            size = len(known)
            for f, p in tuple(known.items()):
                self.tick()
                if isinstance(f, Binary):
                    if f.op == BinaryOp.AND:
                        known.setdefault(f.left, _Plan(f.left, Rule.AND_LEFT, (p,)))
                        known.setdefault(f.right, _Plan(f.right, Rule.AND_RIGHT, (p,)))
                    elif f.op == BinaryOp.IFF:
                        for a, b, rule in ((f.left, f.right, Rule.IFF_LEFT),
                                           (f.right, f.left, Rule.IFF_RIGHT)):
                            arrow = Binary(BinaryOp.IMPLIES, a, b)
                            known.setdefault(arrow, _Plan(arrow, rule, (p,)))
                    elif f.op == BinaryOp.IMPLIES and f.left in known:
                        known.setdefault(f.right, _Plan(f.right, Rule.IMP_ELIM,
                                                        (p, known[f.left])))
                elif isinstance(f, Not):
                    if isinstance(f.operand, Not):
                        a = f.operand.operand
                        known.setdefault(a, _Plan(a, Rule.DNE, (p,)))
                    if f.operand in known:
                        known.setdefault(_FALSE, _Plan(_FALSE, Rule.NOT_ELIM,
                                                        (known[f.operand], p)))
            if len(known) == size or _FALSE in known:
                return known

    def solve(self, goal: Formula, context: dict[Formula, _Plan], depth: int) -> _Plan | None:
        self.tick()
        known = self.saturate(context)
        if goal in known:
            return known[goal]
        if _FALSE in known:
            return _Plan(goal, Rule.FALSE_ELIM, (known[_FALSE],))
        if goal == _TRUE:
            return _Plan(goal, Rule.TRUE_INTRO)
        if depth == 0:
            return None
        key = (frozenset(known), goal)
        if key in self.active:
            return None
        self.active.add(key)
        try:
            return self.branch(goal, known, depth - 1)
        finally:
            self.active.remove(key)

    def under(self, assumption, goal, known, depth):
        extended = known.copy()
        extended[assumption] = _Plan(assumption)
        self.scope_depth += 1
        try:
            return self.solve(goal, extended, depth)
        finally:
            self.scope_depth -= 1

    def candidates(self, goal, known):
        if isinstance(goal, Binary):
            a, b = goal.left, goal.right
            if goal.op == BinaryOp.IMPLIES:
                yield Action(Rule.IMP_INTRO, (b,), assumptions=(a,))
            elif goal.op == BinaryOp.AND:
                yield Action(Rule.AND_INTRO, (a, b))
            elif goal.op == BinaryOp.OR:
                yield Action(Rule.OR_LEFT, (a,))
                yield Action(Rule.OR_RIGHT, (b,))
            elif goal.op == BinaryOp.IFF:
                yield Action(Rule.IFF_INTRO, (Binary(BinaryOp.IMPLIES, a, b),
                                             Binary(BinaryOp.IMPLIES, b, a)))
        elif isinstance(goal, Not):
            yield Action(Rule.NOT_INTRO, (_FALSE,), assumptions=(goal.operand,))
        for f in known:
            self.tick()
            if isinstance(f, Binary) and f.op == BinaryOp.IMPLIES and f.right == goal:
                yield Action(Rule.IMP_ELIM, (f.left,), source=f)
            if goal == _FALSE and isinstance(f, Not):
                yield Action(Rule.NOT_ELIM, (f.operand,), source=f)
        for f in known:
            self.tick()
            if (isinstance(f, Binary) and f.op == BinaryOp.OR
                    and f.left not in known and f.right not in known):
                yield Action(Rule.OR_ELIM, (goal, goal), source=f,
                             assumptions=(f.left, f.right))
        if goal != _FALSE and not isinstance(goal, Not) and Not(goal) not in known:
            yield Action(Rule.DNE, (_FALSE,), assumptions=(Not(goal),))

    def apply(self, action, goal, known, depth):
        rule = action.rule
        if action.assumptions:
            blocks = []
            for assumption, subgoal in zip(action.assumptions, action.goals):
                result = self.under(assumption, subgoal, known, depth)
                if result is None:
                    return None
                blocks.append((assumption, result))
            if rule == Rule.DNE:
                double = _Plan(Not(Not(goal)), Rule.NOT_INTRO, blocks=tuple(blocks))
                return _Plan(goal, Rule.DNE, (double,))
            refs = (known[action.source],) if action.source is not None else ()
            return _Plan(goal, rule, refs, tuple(blocks))
        refs = []
        for subgoal in action.goals:
            result = self.solve(subgoal, known, depth)
            if result is None:
                return None
            refs.append(result)
        if rule == Rule.IMP_ELIM:
            refs.insert(0, known[action.source])
        elif rule == Rule.NOT_ELIM:
            refs.append(known[action.source])
        return _Plan(goal, rule, tuple(refs))

    def branch(self, goal, known, depth):
        actions = tuple(self.candidates(goal, known))
        state = SearchState(goal, tuple(known), self.scope_depth, depth)
        scores = None
        if self.scorer is not None and len(actions) > 1:
            scores = tuple(self.scorer(state, actions))
            if len(scores) != len(actions) or not all(isfinite(s) for s in scores):
                raise SearchError("Invalid search action scores")
        order = list(range(len(actions)))
        if scores is not None:
            order.sort(key=lambda i: -scores[i])
        row = self.trace.start(state, actions, order, scores) if self.trace is not None else None
        for i in order:
            self.tick()
            if row is not None:
                row["outcomes"][i] = "interrupted"
            result = self.apply(actions[i], goal, known, depth)
            if row is not None:
                row["outcomes"][i] = "success" if result is not None else "failed"
            if result is not None:
                return result
        return None


def _materialize(plan: _Plan, premises: tuple[Formula, ...], max_lines: int) -> Proof:
    """Replay a successful plan using the builder, with separate scope caches."""
    deduction = Deduction(premises)
    bindings = {line.formula: line.number for line in deduction.lines}
    count = len(premises)

    def check_line():
        nonlocal count
        if count >= max_lines:
            raise _Limit("Proof line budget exhausted")
        count += 1

    def finish_scope(number, formula):
        last = deduction.lines[-1]
        if last.number != number or last.scope != deduction.scope:
            check_line()
            return deduction.derive(Rule.REITERATE, (number,), conclusion=formula).number
        return number

    def emit(node, env, cache):
        if node.rule is None:
            return env[node.formula]
        if node in cache:
            return cache[node]
        refs = tuple(emit(ref, env, cache) for ref in node.refs)
        blocks = []
        for assumption, subplan in node.blocks:
            check_line()
            opened = deduction.assume(assumption)
            number = emit(subplan, {**env, assumption: opened.number}, cache.copy())
            finish_scope(number, subplan.formula)
            blocks.append(deduction.close().assumption.number)
        check_line()
        line = deduction.derive(node.rule, refs, blocks=blocks, conclusion=node.formula)
        cache[node] = line.number
        return line.number

    number = emit(plan, bindings, {})
    finish_scope(number, plan.formula)
    return deduction.finish(plan.formula)


def _bounded(name, value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise SearchError(f"{name} must be an integer between {low} and {high}")


def _prepare(goal, premises, max_depth, max_states, max_lines, max_atoms):
    _bounded("max_depth", max_depth, 0, 32)
    _bounded("max_states", max_states, 1, 1_000_000)
    _bounded("max_lines", max_lines, 1, MAX_LINES)
    _bounded("max_atoms", max_atoms, 0, 16)
    premises = tuple(premises)
    if len(premises) > min(128, max_lines):
        raise SearchError("Too many premises for search limits")
    try:
        for formula in (*premises, goal):
            validate_formula(formula)
            stack = [(formula, 0)]
            while stack:
                node, depth = stack.pop()
                if depth > 60:
                    raise SearchError("Search input exceeds formula depth 60")
                stack.extend((child, depth + 1) for child in children(node))
        if sum(1 for f in (*premises, goal) for _ in walk(f)) > 4096:
            raise SearchError("Search input exceeds 4096 formula nodes")
    except VerificationError as exc:
        raise SearchError(str(exc)) from exc
    valuations = 0
    variables = {name for f in (*premises, goal) for name in atoms(f)}
    if len(variables) <= max_atoms:
        check = entails(premises, goal, max_atoms=max_atoms)
        valuations = check.examined
        if check.countermodel is not None:
            return premises, valuations, check.countermodel
    return premises, valuations, None


def prove(
    goal: Formula, premises: Iterable[Formula] = (), *, max_depth: int = DEFAULT_MAX_DEPTH,
    max_states: int = DEFAULT_MAX_STATES, max_lines: int = DEFAULT_MAX_LINES,
    max_atoms: int = DEFAULT_MAX_ATOMS, scorer: Scorer | None = None,
    trace: Trace | None = None,
) -> SearchResult:
    """Return a checked proof, a real countermodel, or an inconclusive search result.

    The heuristic proof search is not guaranteed to find every valid proposition.
    The optional semantic precheck is bounded independently by max_atoms.
    """
    premises, valuations, countermodel = _prepare(
        goal, premises, max_depth, max_states, max_lines, max_atoms
    )
    if countermodel is not None:
        return SearchResult(Status.COUNTERMODEL, None, countermodel, 0, 0,
                            valuations, "Countermodel found by classical semantics")
    search = _Search(max_states, scorer, trace)
    known = {p: _Plan(p) for p in premises}
    depth = 0
    try:
        for depth in range(max_depth + 1):
            plan = search.solve(goal, known, depth)
            if plan is not None:
                proof = _materialize(plan, premises, max_lines)
                verify(proof, expected_goal=goal, expected_premises=premises)
                return SearchResult(Status.PROVED, proof, None, search.states, depth,
                                    valuations, "Independently verified proof")
    except _Limit as exc:
        reason = str(exc)
    except RecursionError:
        reason = "Python recursion limit reached"
    else:
        reason = "Search depth exhausted"
    return SearchResult(Status.UNKNOWN, None, None, search.states, depth, valuations, reason)
