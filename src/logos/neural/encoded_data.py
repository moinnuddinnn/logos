"""Export fixed-schema feature rows from independently audited source data."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory

from logos.datasets.generator import SPLITS, digest
from logos.datasets.storage import load_audited_dataset
from logos.neural.encoding import (
    DEFAULT_MAX_TOKENS,
    FEATURE_NAMES,
    LABELS,
    SCHEMA,
    TOKENS,
    EncodingError,
    encode_example,
)


def export_encoded(source: str | Path, output: str | Path, *, order: str = "prefix",
                   max_tokens: int = DEFAULT_MAX_TOKENS) -> dict:
    """Preserve source splits and fail atomically if any row cannot be encoded."""
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise EncodingError(f"Output already exists: {output}")
    records, _ = load_audited_dataset(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"schema": SCHEMA, "order": order, "max_tokens": max_tokens,
                "tokens": list(TOKENS), "labels": list(LABELS),
                "feature_names": list(FEATURE_NAMES), "source_digest": digest(records),
                "splits": {}}
    with TemporaryDirectory(prefix=".logos-encoded-", dir=output.parent) as temp:
        target = Path(temp) / "encoded"
        target.mkdir()
        for split in SPLITS:
            count, longest = 0, 0
            label_counts = [0] * len(LABELS)
            hasher = hashlib.sha256()
            with (target / f"{split}.jsonl").open("wb") as stream:
                for record in records:
                    if record["split"] != split:
                        continue
                    for example in record["examples"]:
                        try:
                            encoded = encode_example(example, order=order, max_tokens=max_tokens)
                        except EncodingError as exc:
                            raise EncodingError(f"{record['id']} line {example['line']}: {exc}") from exc
                        row = {**asdict(encoded), "problem_id": record["id"],
                               "group": record["group"], "line": example["line"]}
                        raw = (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()
                        stream.write(raw)
                        hasher.update(raw)
                        count += 1
                        longest = max(longest, len(encoded.input_ids))
                        label_counts[encoded.label] += 1
            manifest["splits"][split] = {"examples": count, "max_length": longest,
                                         "label_counts": label_counts, "sha256": hasher.hexdigest()}
        (target / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True)
                                              + "\n", encoding="utf-8")
        target.rename(output)
    return manifest
