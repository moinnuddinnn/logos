import hashlib
import json

import pytest

from logos.datasets import DatasetError, generate, write_dataset
from logos.neural.encoded_data import export_encoded
from logos.neural.encoding import FEATURE_NAMES, LABELS, TOKENS, EncodingError


@pytest.fixture
def source(tmp_path):
    records, outcomes = generate(count=30, seed=42)
    path = tmp_path / 'source'
    write_dataset(path, records, {'count': 30}, outcomes)
    return path, records


def test_export(source, tmp_path):
    path, records = source
    output = tmp_path / 'encoded'
    manifest = export_encoded(path, output)
    assert manifest['tokens'] == list(TOKENS)
    assert manifest['labels'] == list(LABELS)
    assert manifest['feature_names'] == list(FEATURE_NAMES)
    for split, stats in manifest['splits'].items():
        raw = (output / f'{split}.jsonl').read_bytes()
        rows = [json.loads(r) for r in raw.splitlines()]
        expected = [(r['id'], e['line'], LABELS.index(e['label'])) for r in records
                    if r['split'] == split for e in r['examples']]
        assert [(r['problem_id'], r['line'], r['label']) for r in rows] == expected
        assert stats['examples'] == len(expected) == sum(stats['label_counts'])
        assert stats['sha256'] == hashlib.sha256(raw).hexdigest()
        assert all(len(r['features']) == len(FEATURE_NAMES) for r in rows)
        assert all(len(r['input_ids']) == len(r['segment_ids']) for r in rows)
    second = tmp_path / 'again'
    assert export_encoded(path, second) == manifest
    assert all(p.read_bytes() == (second / p.name).read_bytes() for p in output.iterdir())
    with pytest.raises(EncodingError, match='already exists'):
        export_encoded(path, output)


def test_atomic_failure(source, tmp_path):
    path, _ = source
    output = tmp_path / 'bad'
    with pytest.raises(EncodingError, match='budget'):
        export_encoded(path, output, max_tokens=5)
    assert not output.exists()


def test_reject_corrupt_source(source, tmp_path):
    path, _ = source
    (path / 'train.jsonl').write_text('{}\n')
    with pytest.raises(DatasetError):
        export_encoded(path, tmp_path / 'bad')
    assert not (tmp_path / 'bad').exists()
