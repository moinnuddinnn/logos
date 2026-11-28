"""Reproducible, kernel-checked synthetic propositional proof data."""

import hashlib
import json
import random
from dataclasses import dataclass

from logos.logic.ast import Atom, Binary, BinaryOp, Constant, Formula, Not, format_formula
from logos.proof.deduction import Proof, Rule
from logos.search.prover import Status, prove
from logos.verification.certificate import to_document
from logos.verification.kernel import verify

SCHEMA = "logos-dataset-v1"
SPLITS = ("train", "validation", "test")


class DatasetError(ValueError):
    """Invalid dataset request or dataset integrity failure."""


@dataclass(frozen=True)
class Problem:
    family: str
    goal: Formula
    premises: tuple[Formula, ...] = ()


def text(formula: Formula) -> str:
    return format_formula(formula, ascii=True)


def digest(value) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(data.encode()).hexdigest()


def problem_key(goal: Formula, premises: tuple[Formula, ...], *, alpha=False) -> str:
    """Order-sensitive structural key, optionally invariant under atom renaming."""
    names = {}

    def rename(f):
        if isinstance(f, Atom):
            return Atom(names.setdefault(f.name, f"V{len(names)}"))
        if isinstance(f, Not):
            return Not(rename(f.operand))
        if isinstance(f, Binary):
            return Binary(f.op, rename(f.left), rename(f.right))
        return f

    formulas = (*premises, goal)
    if alpha:
        formulas = tuple(rename(f) for f in formulas)
    return digest([text(f) for f in formulas])


def split_for(group: str) -> str:
    bucket = int(group[:16], 16) % 100
    return "train" if bucket < 80 else "validation" if bucket < 90 else "test"


def random_formula(rng: random.Random, depth: int, pool: tuple[str, ...]) -> Formula:
    if depth == 0 or rng.random() < 0.35:
        if rng.random() < 0.08:
            return Constant(rng.choice((True, False)))
        return Atom(rng.choice(pool))
    if rng.random() < 0.25:
        return Not(random_formula(rng, depth - 1, pool))
    return Binary(rng.choice(tuple(BinaryOp)), random_formula(rng, depth - 1, pool),
                  random_formula(rng, depth - 1, pool))


def candidate(rng: random.Random, depth: int, atom_count: int) -> Problem:
    pool = tuple(f"P{i}" for i in range(atom_count))
    a, b, c = (random_formula(rng, depth, pool) for _ in range(3))

    def imp(x, y):
        return Binary(BinaryOp.IMPLIES, x, y)

    def conj(x, y):
        return Binary(BinaryOp.AND, x, y)

    def disj(x, y):
        return Binary(BinaryOp.OR, x, y)

    def iff(x, y):
        return Binary(BinaryOp.IFF, x, y)

    problems = (
        Problem("identity", imp(a, a)),
        Problem("and_commutes", imp(conj(a, b), conj(b, a))),
        Problem("and_intro", conj(a, b), (a, b)),
        Problem("and_right", b, (conj(a, b),)),
        Problem("and_left", a, (conj(a, b),)),
        Problem("or_left", disj(a, b), (a,)),
        Problem("or_right", disj(a, b), (b,)),
        Problem("modus_ponens", b, (imp(a, b), a)),
        Problem("modus_tollens", Not(a), (imp(a, b), Not(b))),
        Problem("syllogism", imp(a, c), (imp(a, b), imp(b, c))),
        Problem("cases", c, (disj(a, b), imp(a, c), imp(b, c))),
        Problem("excluded_middle", disj(a, Not(a))),
        Problem("double_negation", a, (Not(Not(a)),)),
        Problem("explosion", b, (a, Not(a))),
        Problem("iff_intro", iff(a, b), (imp(a, b), imp(b, a))),
        Problem("iff_left", imp(a, b), (iff(a, b),)),
        Problem("iff_right", imp(b, a), (iff(a, b),)),
        Problem("truth_intro", Constant(True), (a,)),
        Problem("negation", Not(conj(a, Not(a)))),
        Problem("random", a),
    )
    return rng.choice(problems)


def trajectory(proof: Proof) -> list[dict]:
    """Teacher-forced local conclusion prediction, not a search-state trace.

    Only prior visible lines and already-closed immediate child blocks are inputs.
    The refs/blocks fields are supervision, never input features.
    """
    verify(proof)
    labels = {r.value for r in Rule}
    result = []
    for index, line in enumerate(proof.lines):
        if line.rule not in labels:
            continue
        scope = line.scope
        visible = [p for p in proof.lines[:index] if scope[:len(p.scope)] == p.scope]
        closed = [b for b in proof.subproofs if b.conclusion.number < line.number
                  and b.assumption.scope[:-1] == scope]
        result.append({
            "line": line.number,
            "goal": text(line.formula),
            "scope": list(scope),
            "context": [{"line": p.number, "formula": text(p.formula)} for p in visible],
            "closed_blocks": [{"assumption": b.assumption.number,
                               "conclusion": b.conclusion.number,
                               "hypothesis": text(b.assumption.formula),
                               "result": text(b.conclusion.formula)} for b in closed],
            "label": line.rule, "refs": list(line.refs), "blocks": list(line.blocks),
        })
    return result


def make_record(problem: Problem, proof: Proof, states: int, depth: int) -> dict:
    verify(proof, expected_goal=problem.goal, expected_premises=problem.premises)
    examples = trajectory(proof)
    group = problem_key(problem.goal, problem.premises, alpha=True)
    size = len(proof.lines)
    return {"schema": SCHEMA, "id": problem_key(problem.goal, problem.premises),
            "group": group, "split": split_for(group), "family": problem.family,
            "difficulty": "easy" if size <= 4 else "medium" if size <= 10 else "hard",
            "search": {"work": states, "depth": depth},
            "certificate": to_document(proof), "examples": examples}


def generate(count: int = 100, *, seed: int = 42, formula_depth: int = 2,
             atom_count: int = 5, max_states: int = 10_000, max_attempts: int | None = None):
    """Return exactly count unique checked problems or raise; never silently truncate."""
    if type(count) is not int or not 1 <= count <= 5000:
        raise DatasetError("count must be an integer between 1 and 5000")
    if max_attempts is None:
        max_attempts = count * 30
    for name, value, low, high in (("seed", seed, 0, 2**32 - 1),
                                   ("formula_depth", formula_depth, 0, 4),
                                   ("atom_count", atom_count, 1, 10),
                                   ("max_states", max_states, 1, 100_000),
                                   ("max_attempts", max_attempts, 1, 150_000)):
        if type(value) is not int or not low <= value <= high:
            raise DatasetError(f"{name} must be an integer between {low} and {high}")
    rng = random.Random(seed)
    records = []
    seen = set()
    outcomes = {"attempts": 0, "duplicate": 0, "countermodel": 0, "unknown": 0,
                "no_actions": 0}
    for _ in range(max_attempts):
        outcomes["attempts"] += 1
        p = candidate(rng, formula_depth, atom_count)
        key = problem_key(p.goal, p.premises)
        if key in seen:
            outcomes["duplicate"] += 1
            continue
        seen.add(key)
        result = prove(p.goal, p.premises, max_states=max_states, max_atoms=atom_count,
                       max_lines=256)
        if result.status == Status.COUNTERMODEL:
            outcomes["countermodel"] += 1
        elif result.status == Status.UNKNOWN:
            outcomes["unknown"] += 1
        else:
            record = make_record(p, result.proof, result.states, result.depth)
            if not record["examples"]:
                outcomes["no_actions"] += 1
                continue
            records.append(record)
            if len(records) == count:
                return records, outcomes
    raise DatasetError(f"Generated {len(records)}/{count} after {max_attempts} attempts; "
                       "increase attempt budget or formula diversity")
