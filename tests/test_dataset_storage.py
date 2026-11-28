import json

import pytest

from logos.datasets import DatasetError, audit_dataset, generate, write_dataset
from logos.datasets.generator import SPLITS, digest
from logos.datasets.storage import statistics


@pytest.fixture
def stored(tmp_path):
    records, outcomes = generate(30)
    path = tmp_path / "data"
    manifest = write_dataset(path, records, {"count": 30}, outcomes)
    return path, manifest, records


def test_roundtrip(stored):
    path, manifest, records = stored
    assert audit_dataset(path) == manifest["statistics"] == statistics(records)
    assert sum(len((path / f"{s}.jsonl").read_text().splitlines()) for s in SPLITS) == 30
    with pytest.raises(DatasetError, match="already exists"):
        write_dataset(path, records, {}, {})


def test_reproducible_files(stored, tmp_path):
    path, _, records = stored
    other = tmp_path / "copy"
    manifest = json.loads((path / "manifest.json").read_text())
    write_dataset(other, records, manifest["config"], manifest["outcomes"])
    for p in path.iterdir():
        assert p.read_bytes() == (other / p.name).read_bytes()


@pytest.mark.parametrize("attack", ["label", "goal", "future", "split", "duplicate", "hash"])
def test_corrupted_data(stored, attack):
    path, manifest, _ = stored
    target = path / "train.jsonl"
    rows = [json.loads(line) for line in target.read_text().splitlines()]
    if attack == "label":
        rows[0]["examples"][0]["label"] = "fake_rule"
    elif attack == "goal":
        rows[0]["certificate"]["goal"] = "Fake"
    elif attack == "future":
        rows[0]["examples"][0]["context"].append({"line": 999, "formula": "Fake"})
    elif attack == "split":
        rows[0]["split"] = "test"
    elif attack == "duplicate":
        rows.append(rows[0])
    else:
        manifest["hashes"]["train"] = "bad"
    if attack != "hash":
        manifest["hashes"]["train"] = digest(rows)
    target.write_text("".join(json.dumps(row) + "\n" for row in rows))
    (path / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(DatasetError):
        audit_dataset(path)


def test_manifest_mismatch(stored):
    path, manifest, _ = stored
    manifest["statistics"]["problems"] = 0
    (path / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(DatasetError, match="statistics"):
        audit_dataset(path)


def test_missing_dataset(tmp_path):
    with pytest.raises(DatasetError):
        audit_dataset(tmp_path / "missing")
