"""Strict, versioned JSON interchange for independently checked proofs."""

import hashlib
import json
from pathlib import Path

from logos.logic.ast import format_formula
from logos.parser.parser import parse
from logos.proof.deduction import Line, Proof, Subproof
from logos.verification.kernel import MAX_LINES, VerificationError, validate_formula, verify

SCHEMA = "logos-proof-v1"
MAX_BYTES = 4_000_000


def _object(value, keys):
    if type(value) is not dict or set(value) != set(keys):
        raise VerificationError("Unexpected certificate fields")
    return value


def _array(value):
    if type(value) is not list or len(value) > MAX_LINES:
        raise VerificationError("Invalid certificate array")
    return value


def _integer(value):
    if type(value) is not int or not 1 <= value <= MAX_LINES:
        raise VerificationError("Invalid line ID")
    return value


def _formula(value):
    if type(value) is not str or len(value) > 40_000:
        raise VerificationError("Invalid formula text")
    try:
        formula = parse(value)
        validate_formula(formula)
        return formula
    except (ValueError, RecursionError) as exc:
        raise VerificationError(f"Invalid certificate formula: {exc}") from exc


def _ids(value):
    return tuple(_integer(n) for n in _array(value))


def _text(formula):
    value = format_formula(formula, ascii=True)
    if len(value) > 40_000:
        raise VerificationError("Invalid formula text")
    return value


def to_document(proof: Proof) -> dict:
    verify(proof)
    return {
        "schema": SCHEMA,
        "premises": [_text(p) for p in proof.premises],
        "goal": _text(proof.goal),
        "lines": [{"number": line.number, "formula": _text(line.formula), "rule": line.rule,
                   "scope": list(line.scope), "refs": list(line.refs), "blocks": list(line.blocks)}
                  for line in proof.lines],
        "subproofs": [{"assumption": b.assumption.number, "conclusion": b.conclusion.number}
                      for b in proof.subproofs],
    }


def from_document(document: dict) -> Proof:
    data = _object(document, {"schema", "premises", "goal", "lines", "subproofs"})
    if data["schema"] != SCHEMA:
        raise VerificationError("Unsupported certificate schema")
    premises = tuple(_formula(p) for p in _array(data["premises"]))
    goal = _formula(data["goal"])
    lines = []
    for item in _array(data["lines"]):
        row = _object(item, {"number", "formula", "rule", "scope", "refs", "blocks"})
        if type(row["rule"]) is not str:
            raise VerificationError("Invalid rule name")
        lines.append(Line(_integer(row["number"]), _formula(row["formula"]), row["rule"],
                          _ids(row["scope"]), _ids(row["refs"]), _ids(row["blocks"])))
    blocks = []
    for item in _array(data["subproofs"]):
        row = _object(item, {"assumption", "conclusion"})
        a, c = _integer(row["assumption"]), _integer(row["conclusion"])
        if max(a, c) > len(lines):
            raise VerificationError("Unknown subproof line")
        blocks.append(Subproof(lines[a - 1], lines[c - 1]))
    proof = Proof(premises, goal, tuple(lines), tuple(blocks))
    verify(proof)
    return proof


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise VerificationError(f"Duplicate JSON field: {key}")
        result[key] = value
    return result


def dumps(proof: Proof) -> str:
    data = json.dumps(to_document(proof), ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    if len(data.encode("utf-8")) > MAX_BYTES:
        raise VerificationError("Certificate exceeds byte limit")
    return data


def loads(data: str) -> Proof:
    try:
        if len(data.encode("utf-8")) > MAX_BYTES:
            raise VerificationError("Certificate exceeds byte limit")
        return from_document(json.loads(data, object_pairs_hook=_unique))
    except (ValueError, RecursionError) as exc:
        raise VerificationError(f"Invalid certificate: {exc}") from exc


def save_certificate(proof: Proof, path: str | Path) -> None:
    try:
        Path(path).write_text(dumps(proof), encoding="utf-8")
    except OSError as exc:
        raise VerificationError(f"Cannot write certificate: {exc}") from exc


def load_certificate(path: str | Path) -> Proof:
    try:
        with Path(path).open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise VerificationError("Certificate exceeds byte limit")
        return loads(data.decode("utf-8"))
    except (OSError, UnicodeError) as exc:
        raise VerificationError(f"Cannot read certificate: {exc}") from exc


def fingerprint(proof: Proof) -> str:
    """Canonical certificate SHA-256; not a signature or proof of authorship."""
    return hashlib.sha256(dumps(proof).encode("utf-8")).hexdigest()
