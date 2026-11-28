import random

import pytest

from logos.datasets.generator import (
    SPLITS,
    DatasetError,
    Problem,
    candidate,
    generate,
    make_record,
    problem_key,
    random_formula,
    split_for,
    trajectory,
)
from logos.logic.ast import atoms
from logos.logic.semantics import entails
from logos.parser import parse
from logos.search import prove
from logos.verification.certificate import from_document
from logos.verification.kernel import VerificationError


@pytest.fixture(scope="module")
def generated():
    return generate(100, seed=42)


def test_alpha_key():
    a = problem_key(parse("A -> B"), (parse("A"),), alpha=True)
    b = problem_key(parse("X -> Y"), (parse("X"),), alpha=True)
    assert a == b
    assert a != problem_key(parse("X -> X"), (parse("X"),), alpha=True)
    assert problem_key(parse("A"), ()) != problem_key(parse("X"), ())
    assert split_for(a) in SPLITS


def test_random_formula():
    rng = random.Random(81)
    for _ in range(100):
        assert atoms(random_formula(rng, 3, ("X", "Y"))) <= {"X", "Y"}


def test_templates_valid():
    rng = random.Random(3)
    families = set()
    for _ in range(200):
        p = candidate(rng, 2, 4)
        families.add(p.family)
        if p.family != "random":
            assert entails(p.premises, p.goal).valid
    assert len(families) == 20


def test_reproducible(generated):
    assert generated == generate(100, seed=42)
    assert generated != generate(100, seed=43)


def test_verified_unique_split(generated):
    records, outcomes = generated
    assert len(records) == len({r["id"] for r in records}) == 100
    assert outcomes["attempts"] >= 100
    assert outcomes["attempts"] == len(records) + sum(
        v for k, v in outcomes.items() if k != "attempts"
    )
    groups = {}
    for record in records:
        proof = from_document(record["certificate"])
        assert trajectory(proof) == record["examples"]
        assert record["examples"]
        assert groups.setdefault(record["group"], record["split"]) == record["split"]
    assert set(groups.values()) == set(SPLITS)


def test_scope_and_targets():
    goal = parse("R")
    premises = tuple(map(parse, ("P | Q", "P -> R", "Q -> R")))
    proof = prove(goal, premises).proof
    examples = trajectory(proof)
    case = next(e for e in examples if e["label"] == "or_elim")
    assert [p["line"] for p in case["context"]] == [1, 2, 3]
    assert len(case["closed_blocks"]) == 2
    for e in examples:
        assert all(p["line"] < e["line"] for p in e["context"])
        assert set(e["refs"]) <= {p["line"] for p in e["context"]}
        assert set(e["blocks"]) <= {b["assumption"] for b in e["closed_blocks"]}
        assert all(b["conclusion"] < e["line"] for b in e["closed_blocks"])
    sibling = next(e for e in examples if e["scope"] == [6])
    assert {p["line"] for p in sibling["context"]} == {1, 2, 3, 6}


def test_wrong_goal_rejected():
    proof = prove(parse("P -> P")).proof
    with pytest.raises(VerificationError):
        make_record(Problem("wrong", parse("Q")), proof, 0, 0)


@pytest.mark.parametrize("kwargs", [
    {"count": 0}, {"count": True}, {"seed": -1}, {"formula_depth": 5},
    {"atom_count": 0}, {"max_states": 0}, {"max_attempts": 0},
])
def test_invalid_config(kwargs):
    with pytest.raises(DatasetError):
        generate(**kwargs)


def test_attempt_limit():
    with pytest.raises(DatasetError, match="Generated"):
        generate(10, max_attempts=1)
