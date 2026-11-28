"""JSONL persistence, statistics and independent dataset auditing."""

import json
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from logos.datasets.generator import (
    SCHEMA,
    SPLITS,
    DatasetError,
    Problem,
    digest,
    make_record,
)
from logos.verification.certificate import from_document

MAX_ROW_BYTES = 8_000_000


def statistics(records: list[dict]) -> dict:
    splits = {}
    for split in SPLITS:
        subset = [r for r in records if r["split"] == split]
        labels = Counter(e["label"] for r in subset for e in r["examples"])
        splits[split] = {"problems": len(subset), "examples": sum(labels.values()),
                         "groups": len({r["group"] for r in subset}),
                         "labels": dict(sorted(labels.items()))}
    return {"problems": len(records), "examples": sum(s["examples"] for s in splits.values()),
            "splits": splits,
            "families": dict(sorted(Counter(r["family"] for r in records).items())),
            "difficulty": dict(sorted(Counter(r["difficulty"] for r in records).items()))}


def write_dataset(path: str | Path, records: list[dict], config: dict, outcomes: dict) -> dict:
    """Publish a new directory only after all files have been written successfully."""
    path = Path(path)
    if path.exists() or path.is_symlink():
        raise DatasetError(f"Output already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"schema": SCHEMA, "config": config, "outcomes": outcomes,
                "statistics": statistics(records), "hashes": {}}
    with TemporaryDirectory(prefix=".logos-", dir=path.parent) as temp:
        target = Path(temp) / "dataset"
        target.mkdir()
        for split in SPLITS:
            subset = [r for r in records if r["split"] == split]
            manifest["hashes"][split] = digest(subset)
            with (target / f"{split}.jsonl").open("w", encoding="utf-8") as stream:
                for record in subset:
                    row = json.dumps(record, sort_keys=True, ensure_ascii=True)
                    if len(row.encode()) > MAX_ROW_BYTES:
                        raise DatasetError("Dataset row exceeds byte limit")
                    stream.write(row + "\n")
        (target / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)
                                              + "\n", encoding="utf-8")
        target.rename(path)
    return manifest


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise DatasetError(f"Duplicate JSON key: {key}")
        obj[key] = value
    return obj


def load_audited_dataset(path: str | Path) -> tuple[list[dict], dict]:
    """Recheck all proof certificates, labels, split keys, and manifest statistics."""
    path = Path(path)
    try:
        manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"),
                              object_pairs_hook=_unique)
        if manifest["schema"] != SCHEMA:
            raise DatasetError("Unexpected dataset schema")
        records = []
        seen = set()
        for split in SPLITS:
            subset = []
            with (path / f"{split}.jsonl").open("rb") as stream:
                while raw := stream.readline(MAX_ROW_BYTES + 1):
                    if len(raw) > MAX_ROW_BYTES or len(records) >= 5000:
                        raise DatasetError("Dataset exceeds audit limits")
                    record = json.loads(raw, object_pairs_hook=_unique)
                    proof = from_document(record["certificate"])
                    work, depth = record["search"]["work"], record["search"]["depth"]
                    if (type(work) is not int or work < 0 or type(depth) is not int
                            or not 0 <= depth <= 32 or type(record["family"]) is not str):
                        raise DatasetError("Invalid metadata")
                    expected = make_record(Problem(record["family"], proof.goal, proof.premises),
                                           proof, work, depth)
                    if digest(record) != digest(expected) or record["split"] != split:
                        raise DatasetError("Invalid proof trajectory or split")
                    if not record["examples"] or record["id"] in seen:
                        raise DatasetError("Duplicate or empty training problem")
                    seen.add(record["id"])
                    subset.append(record)
                    records.append(record)
            if digest(subset) != manifest["hashes"][split]:
                raise DatasetError(f"Hash mismatch: {split}")
        stats = statistics(records)
        if not records or digest(stats) != digest(manifest["statistics"]):
            raise DatasetError("Dataset statistics mismatch")
        return records, stats
    except (OSError, ValueError, TypeError, KeyError, RecursionError) as exc:
        raise DatasetError(f"Dataset audit failed: {exc}") from exc


def audit_dataset(path: str | Path) -> dict:
    """Recheck a source dataset and return its statistics."""
    return load_audited_dataset(path)[1]
