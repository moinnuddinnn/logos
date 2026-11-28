"""Read explicit JSON natural-deduction scripts (not automated proof search)."""

import json
from pathlib import Path

from logos.parser.parser import parse
from logos.proof.deduction import Deduction, Proof, ProofError


def _formula(value):
    if not isinstance(value, str):
        raise ProofError("Formula must be a string")
    return parse(value)


def _list(value):
    if not isinstance(value, list):
        raise ProofError("Expected a JSON array")
    return value


def run_script(document: dict) -> Proof:
    if not isinstance(document, dict) or set(document) != {"premises", "goal", "steps"}:
        raise ProofError("Script requires exactly premises, goal and steps")
    proof = Deduction(_formula(p) for p in _list(document["premises"]))
    goal = _formula(document["goal"])
    for index, step in enumerate(_list(document["steps"]), 1):
        try:
            if not isinstance(step, dict):
                raise ProofError("Step must be an object")
            if set(step) == {"assume"}:
                proof.assume(_formula(step["assume"]))
            elif set(step) == {"close"} and step["close"] is True:
                proof.close()
            elif "rule" in step and set(step) <= {"rule", "refs", "blocks", "conclusion"}:
                if not isinstance(step["rule"], str):
                    raise ProofError("Rule must be a string")
                target = _formula(step["conclusion"]) if "conclusion" in step else None
                proof.derive(step["rule"], _list(step.get("refs", [])),
                             blocks=_list(step.get("blocks", [])), conclusion=target)
            else:
                raise ProofError("Expected assume, close or rule step")
        except ValueError as exc:
            raise ProofError(f"Step {index}: {exc}") from exc
    return proof.finish(goal)


def load_script(path: str | Path) -> Proof:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ProofError(f"Cannot read proof script: {exc}") from exc
    return run_script(data)
