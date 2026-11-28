"""Scoped natural deduction for classical propositional logic."""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import Enum

from logos.logic.ast import Binary, BinaryOp, Constant, Formula, Not, format_formula


class ProofError(ValueError):
    """An invalid proof operation or incomplete proof."""


class Rule(str, Enum):
    REITERATE = "reit"
    AND_INTRO = "and_intro"
    AND_LEFT = "and_left"
    AND_RIGHT = "and_right"
    OR_LEFT = "or_left"
    OR_RIGHT = "or_right"
    OR_ELIM = "or_elim"
    IMP_ELIM = "imp_elim"
    IMP_INTRO = "imp_intro"
    NOT_INTRO = "not_intro"
    NOT_ELIM = "not_elim"
    FALSE_ELIM = "false_elim"
    TRUE_INTRO = "true_intro"
    DNE = "dne"
    IFF_INTRO = "iff_intro"
    IFF_LEFT = "iff_left"
    IFF_RIGHT = "iff_right"


@dataclass(frozen=True)
class Line:
    number: int
    formula: Formula
    rule: str
    scope: tuple[int, ...]
    refs: tuple[int, ...] = ()
    blocks: tuple[int, ...] = ()


@dataclass(frozen=True)
class Subproof:
    assumption: Line
    conclusion: Line


@dataclass(frozen=True)
class Proof:
    premises: tuple[Formula, ...]
    goal: Formula
    lines: tuple[Line, ...]
    subproofs: tuple[Subproof, ...]


_ARITY = {
    Rule.REITERATE: (1, 0), Rule.AND_INTRO: (2, 0),
    Rule.AND_LEFT: (1, 0), Rule.AND_RIGHT: (1, 0),
    Rule.OR_LEFT: (1, 0), Rule.OR_RIGHT: (1, 0), Rule.OR_ELIM: (1, 2),
    Rule.IMP_ELIM: (2, 0), Rule.IMP_INTRO: (0, 1), Rule.NOT_INTRO: (0, 1),
    Rule.NOT_ELIM: (2, 0), Rule.FALSE_ELIM: (1, 0), Rule.TRUE_INTRO: (0, 0),
    Rule.DNE: (1, 0), Rule.IFF_INTRO: (2, 0), Rule.IFF_LEFT: (1, 0),
    Rule.IFF_RIGHT: (1, 0),
}


def _binary(formula: Formula, op: BinaryOp) -> Binary:
    if not isinstance(formula, Binary) or formula.op != op:
        raise ProofError(f"Expected {op.name.lower()} formula")
    return formula


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ProofError(message)


def _infer(rule: Rule, f: tuple[Formula, ...], b: tuple[Subproof, ...],
           target: Formula | None) -> Formula:
    """Compute the only justified result, except for rules requiring a target."""
    if rule == Rule.REITERATE:
        return f[0]
    if rule == Rule.AND_INTRO:
        return Binary(BinaryOp.AND, *f)
    if rule in (Rule.AND_LEFT, Rule.AND_RIGHT):
        pair = _binary(f[0], BinaryOp.AND)
        return pair.left if rule == Rule.AND_LEFT else pair.right
    if rule in (Rule.OR_LEFT, Rule.OR_RIGHT):
        _require(target is not None, "Disjunction introduction requires a target")
        pair = _binary(target, BinaryOp.OR)
        side = pair.left if rule == Rule.OR_LEFT else pair.right
        _require(side == f[0], "Disjunction introduction premise does not match")
        return pair
    if rule == Rule.OR_ELIM:
        pair = _binary(f[0], BinaryOp.OR)
        left, right = b
        _require(left.assumption.formula == pair.left and right.assumption.formula == pair.right,
                 "Case assumptions must match the disjuncts in order")
        _require(left.conclusion.formula == right.conclusion.formula,
                 "Both cases must reach the same conclusion")
        return left.conclusion.formula
    if rule == Rule.IMP_ELIM:
        arrow = _binary(f[0], BinaryOp.IMPLIES)
        _require(arrow.left == f[1], "Implication antecedent does not match")
        return arrow.right
    if rule == Rule.IMP_INTRO:
        return Binary(BinaryOp.IMPLIES, b[0].assumption.formula, b[0].conclusion.formula)
    if rule == Rule.NOT_INTRO:
        _require(b[0].conclusion.formula == Constant(False), "Negation needs a contradiction")
        return Not(b[0].assumption.formula)
    if rule == Rule.NOT_ELIM:
        _require(f[1] == Not(f[0]), "Expected a formula followed by its negation")
        return Constant(False)
    if rule == Rule.FALSE_ELIM:
        _require(f[0] == Constant(False), "Explosion requires false")
        _require(target is not None, "Explosion requires a target")
        return target
    if rule == Rule.TRUE_INTRO:
        return Constant(True)
    if rule == Rule.DNE:
        _require(isinstance(f[0], Not) and isinstance(f[0].operand, Not),
                 "Double negation elimination requires two negations")
        return f[0].operand.operand
    if rule == Rule.IFF_INTRO:
        first = _binary(f[0], BinaryOp.IMPLIES)
        second = _binary(f[1], BinaryOp.IMPLIES)
        _require(first.left == second.right and first.right == second.left,
                 "Biconditional requires opposite implications")
        return Binary(BinaryOp.IFF, first.left, first.right)
    pair = _binary(f[0], BinaryOp.IFF)
    if rule == Rule.IFF_LEFT:
        return Binary(BinaryOp.IMPLIES, pair.left, pair.right)
    return Binary(BinaryOp.IMPLIES, pair.right, pair.left)


class Deduction:
    """Construct a derivation, rejecting invalid steps before mutating state.

    Line IDs are one-based. A scope is the path of open assumption line IDs.
    A closed block is accessible only in its immediate parent scope.
    """

    def __init__(self, premises: Iterable[Formula] = ()):
        self._premises = tuple(premises)
        self._lines: list[Line] = []
        self._scope: tuple[int, ...] = ()
        self._closed: dict[int, Subproof] = {}
        for formula in self._premises:
            self._append(formula, "premise")

    @property
    def lines(self) -> tuple[Line, ...]:
        return tuple(self._lines)

    @property
    def scope(self) -> tuple[int, ...]:
        return self._scope

    def _append(self, formula, rule, refs=(), blocks=()) -> Line:
        line = Line(len(self._lines) + 1, formula, rule, self._scope, refs, blocks)
        self._lines.append(line)
        return line

    def assume(self, formula: Formula) -> Line:
        self._scope += (len(self._lines) + 1,)
        return self._append(formula, "assume")

    def _line(self, number: int) -> Line:
        if type(number) is not int or not 1 <= number <= len(self._lines):
            raise ProofError(f"Unknown line: {number}")
        return self._lines[number - 1]

    def _visible(self, number: int) -> Formula:
        line = self._line(number)
        if self._scope[:len(line.scope)] != line.scope:
            raise ProofError(f"Line {number} is outside the current scope")
        return line.formula

    def close(self) -> Subproof:
        if not self._scope:
            raise ProofError("No open assumption to close")
        last = self._lines[-1]
        if last.scope != self._scope:
            raise ProofError("End the current subproof with a line in its own scope")
        assumption = self._line(self._scope[-1])
        block = Subproof(assumption, last)
        self._closed[assumption.number] = block
        self._scope = self._scope[:-1]
        return block

    def _block(self, number: int) -> Subproof:
        if type(number) is not int or number not in self._closed:
            raise ProofError(f"Unknown closed subproof: {number}")
        block = self._closed[number]
        if block.assumption.scope[:-1] != self._scope:
            raise ProofError(f"Subproof {number} is outside its parent scope")
        return block

    def derive(self, rule: Rule | str, refs: Iterable[int] = (), *,
               blocks: Iterable[int] = (), conclusion: Formula | None = None) -> Line:
        try:
            rule = Rule(rule)
        except ValueError as exc:
            raise ProofError(f"Unknown rule: {rule}") from exc
        refs, blocks = tuple(refs), tuple(blocks)
        if (len(refs), len(blocks)) != _ARITY[rule]:
            n, m = _ARITY[rule]
            raise ProofError(f"{rule.value} requires {n} line reference(s) and {m} subproof(s)")
        if rule == Rule.OR_ELIM and blocks[0] == blocks[1]:
            raise ProofError("Disjunction elimination requires two distinct subproofs")
        f = tuple(self._visible(number) for number in refs)
        b = tuple(self._block(number) for number in blocks)
        result = _infer(rule, f, b, conclusion)
        if conclusion is not None and result != conclusion:
            raise ProofError("Claimed conclusion does not match the inference")
        return self._append(result, rule.value, refs, blocks)

    def finish(self, goal: Formula) -> Proof:
        if self._scope:
            raise ProofError("Cannot finish with undischarged assumptions")
        if not self._lines or self._lines[-1].scope or self._lines[-1].formula != goal:
            raise ProofError("Final top-level line does not match the goal")
        return Proof(self._premises, goal, self.lines, tuple(self._closed.values()))


def format_proof(proof: Proof, *, ascii: bool = False) -> str:
    lines = []
    for line in proof.lines:
        indent = "| " * len(line.scope)
        refs = [str(n) for n in line.refs] + [f"block {n}" for n in line.blocks]
        reason = line.rule + (" " + ", ".join(refs) if refs else "")
        formula = format_formula(line.formula, ascii=ascii)
        lines.append(f"{line.number:>3}. {indent}{formula}  [{reason}]")
    return "\n".join(lines)
