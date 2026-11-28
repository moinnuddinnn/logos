import pytest

from logos.logic.ast import Atom, Not
from logos.logic.semantics import evaluate
from logos.parser import parse
from logos.search import SearchError, Status, prove
from logos.verification.certificate import dumps, loads
from logos.verification.kernel import verify


@pytest.mark.parametrize(("goal", "premises"), [
    ("P -> P", []),
    ("(P & Q) -> (Q & P)", []),
    ("(P -> Q) -> (!Q -> !P)", []),
    ("(P -> Q) & (Q -> R) -> (P -> R)", []),
    ("P | !P", []),
    ("((P -> Q) -> P) -> P", []),
    ("!(P & Q) <-> (!P | !Q)", []),
    ("!!P -> P", []),
    ("true", []),
    ("!false", []),
    ("R", ["P | Q", "P -> R", "Q -> R"]),
    ("R", ["P -> Q", "Q -> R", "P"]),
    ("Q", ["P", "P -> Q"]),
    ("!P", ["P -> Q", "!Q"]),
    ("Q", ["P", "!P"]),
    ("P", ["false"]),
    ("Q", ["P <-> Q", "P"]),
    ("P", ["P <-> Q", "Q"]),
    ("P | Q", ["P"]),
    ("P | Q", ["Q"]),
    ("P", ["P", "Q"]),
    ("P", ["P", "P"]),
    ("P -> Q", ["Q"]),
    ("P -> (Q -> P)", []),
    ("P -> (P -> P)", []),
    ("Q", ["(P & R) -> Q", "P", "R"]),
    ("false", ["P", "!P"]),
])
def test_checked_proofs(goal, premises):
    g, ps = parse(goal), tuple(map(parse, premises))
    result = prove(g, ps)
    assert result.status is Status.PROVED, result
    assert result.countermodel is None
    assert result.proof is not None
    assert verify(result.proof, expected_goal=g, expected_premises=ps).checked_lines > 0
    assert loads(dumps(result.proof)) == result.proof


@pytest.mark.parametrize(("goal", "premises"), [
    ("P -> Q", []), ("P", ["P -> Q", "Q"]), ("false", []),
    ("Q", ["P"]), ("P & Q", ["P"]), ("P <-> Q", []),
])
def test_countermodels(goal, premises):
    g, ps = parse(goal), tuple(map(parse, premises))
    result = prove(g, ps)
    assert result.status is Status.COUNTERMODEL
    assert result.proof is None
    assert result.countermodel is not None
    assert all(evaluate(p, result.countermodel) for p in ps)
    assert not evaluate(g, result.countermodel)


@pytest.mark.parametrize(("limits", "reason"), [
    ({"max_depth": 0}, "depth"), ({"max_states": 1}, "work budget"),
    ({"max_lines": 1}, "line budget"),
])
def test_exhausted_limits(limits, reason):
    result = prove(parse("P -> P"), **limits)
    assert result.status is Status.UNKNOWN
    assert result.proof is None and result.countermodel is None
    assert reason in result.reason


@pytest.mark.parametrize("kwargs", [
    {"max_depth": -1}, {"max_depth": 33}, {"max_states": 0},
    {"max_states": 1000001}, {"max_lines": 0}, {"max_lines": 10001},
    {"max_atoms": -1}, {"max_atoms": 17}, {"max_depth": True},
])
def test_bad_limits(kwargs):
    with pytest.raises(SearchError):
        prove(parse("P"), **kwargs)


def test_skip_semantics_and_cycle_detection():
    goal = parse("Q")
    result = prove(goal, (parse("P -> Q"), parse("Q -> P")), max_atoms=0,
                   max_depth=5, max_states=1000)
    assert result.status is Status.UNKNOWN
    assert result.valuations == 0
    assert result.states <= 1000


def test_skip_semantics_still_proves():
    result = prove(parse("P -> P"), max_atoms=0)
    assert result.status is Status.PROVED and result.valuations == 0


def test_deterministic_search():
    goal = parse("P | !P")
    assert prove(goal) == prove(goal)


def test_input_limits():
    with pytest.raises(SearchError, match="premises"):
        prove(parse("P"), [parse("P")] * 129)
    with pytest.raises(SearchError, match="Invalid atom"):
        prove(Atom(""))
    goal = Atom("P")
    for _ in range(61):
        goal = Not(goal)
    with pytest.raises(SearchError, match="depth"):
        prove(goal)


def test_all_small_binary_tautologies():
    # Exhaustive cross-check of a small deterministic grammar, not a completeness claim.
    for a in ("P", "!P", "true", "false"):
        for b in ("P", "!P", "true", "false"):
            for op in ("&", "|", "->", "<->"):
                goal = parse(f"({a}) {op} ({b})")
                result = prove(goal)
                expected = all(evaluate(goal, {"P": v}) for v in (False, True))
                assert (result.status is Status.PROVED) == expected, (goal, result)
                if not expected:
                    assert result.status is Status.COUNTERMODEL
