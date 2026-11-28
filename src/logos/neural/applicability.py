"""Identify immediately applicable local rules, assuming the supplied context is valid."""

from collections import Counter

from logos.logic.ast import Binary, BinaryOp, Constant, Not
from logos.neural.encoding import LABELS, State
from logos.proof.deduction import Rule


def applicable_rules(state: State) -> tuple[str, ...]:
    """Exact local rule availability, not a recursive proof-search policy.

    Context formulas must be visible and closed blocks accessible in the current scope.
    Equal block pairs may represent distinct blocks, so preserve their multiplicities.
    """
    goal = state.goal
    context = set(state.context)
    blocks = Counter(state.closed_blocks)
    found = set()
    if goal in context:
        found.add(Rule.REITERATE)
    if Constant(False) in context:
        found.add(Rule.FALSE_ELIM)
    if goal == Constant(True):
        found.add(Rule.TRUE_INTRO)
    if Not(Not(goal)) in context:
        found.add(Rule.DNE)
    if goal == Constant(False) and any(Not(f) in context for f in context):
        found.add(Rule.NOT_ELIM)
    if isinstance(goal, Not) and (goal.operand, Constant(False)) in blocks:
        found.add(Rule.NOT_INTRO)
    if isinstance(goal, Binary):
        left, right = goal.left, goal.right
        if goal.op == BinaryOp.AND and left in context and right in context:
            found.add(Rule.AND_INTRO)
        if goal.op == BinaryOp.OR:
            if left in context:
                found.add(Rule.OR_LEFT)
            if right in context:
                found.add(Rule.OR_RIGHT)
        if goal.op == BinaryOp.IMPLIES and (left, right) in blocks:
            found.add(Rule.IMP_INTRO)
        if goal.op == BinaryOp.IFF and (
            Binary(BinaryOp.IMPLIES, left, right) in context
            and Binary(BinaryOp.IMPLIES, right, left) in context
        ):
            found.add(Rule.IFF_INTRO)
    for formula in context:
        if not isinstance(formula, Binary):
            continue
        left, right = formula.left, formula.right
        if formula.op == BinaryOp.AND:
            if left == goal:
                found.add(Rule.AND_LEFT)
            if right == goal:
                found.add(Rule.AND_RIGHT)
        elif formula.op == BinaryOp.IMPLIES and left in context and right == goal:
            found.add(Rule.IMP_ELIM)
        elif formula.op == BinaryOp.IFF:
            if goal == Binary(BinaryOp.IMPLIES, left, right):
                found.add(Rule.IFF_LEFT)
            if goal == Binary(BinaryOp.IMPLIES, right, left):
                found.add(Rule.IFF_RIGHT)
        elif formula.op == BinaryOp.OR:
            a, b = (left, goal), (right, goal)
            if blocks[a] and blocks[b] and (a != b or blocks[a] >= 2):
                found.add(Rule.OR_ELIM)
    return tuple(label for label in LABELS if Rule(label) in found)
