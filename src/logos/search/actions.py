"""Public search action descriptions and bounded diagnostic traces."""

from collections.abc import Callable
from dataclasses import dataclass, field

from logos.logic.ast import Formula, format_formula
from logos.proof.deduction import Rule


@dataclass(frozen=True)
class Action:
    rule: Rule
    goals: tuple[Formula, ...]
    source: Formula | None = None
    assumptions: tuple[Formula, ...] = ()

    def document(self):
        def render(formula):
            return format_formula(formula, ascii=True)

        return {"rule": self.rule.value, "goals": [render(f) for f in self.goals],
                "source": render(self.source) if self.source is not None else None,
                "assumptions": [render(f) for f in self.assumptions]}


@dataclass(frozen=True)
class SearchState:
    goal: Formula
    context: tuple[Formula, ...]
    scope_depth: int
    remaining_depth: int


Scorer = Callable[[SearchState, tuple[Action, ...]], tuple[float, ...]]


@dataclass
class Trace:
    """Diagnostic outcomes are local to a bounded search, not truth labels."""

    limit: int = 2000
    decisions: list[dict] = field(default_factory=list, init=False)
    dropped: int = field(default=0, init=False)

    def __post_init__(self):
        if type(self.limit) is not int or not 0 <= self.limit <= 10000:
            raise ValueError("Trace limit must be between 0 and 10000")

    def start(self, state, actions, order, scores):
        if len(self.decisions) >= self.limit:
            self.dropped += 1
            return None
        row = {"goal": format_formula(state.goal, ascii=True),
               "context": [format_formula(f, ascii=True) for f in state.context],
               "scope_depth": state.scope_depth, "remaining_depth": state.remaining_depth,
               "actions": [a.document() for a in actions], "order": list(order),
               "scores": list(scores) if scores is not None else None,
               "outcomes": ["untried"] * len(actions)}
        self.decisions.append(row)
        return row
