import json
from pathlib import Path

import pytest

from logos.proof.script import load_script
from logos.verification.certificate import (
    dumps,
    fingerprint,
    from_document,
    load_certificate,
    loads,
    save_certificate,
    to_document,
)
from logos.verification.kernel import VerificationError


@pytest.mark.parametrize('path', sorted(Path('examples/proofs').glob('*.json')))
def test_roundtrip(path, tmp_path):
    proof = load_script(path)
    target = tmp_path / 'proof.json'
    save_certificate(proof, target)
    assert load_certificate(target) == proof
    assert loads(dumps(proof)) == proof
    assert fingerprint(proof) == fingerprint(load_certificate(target))
    assert len(fingerprint(proof)) == 64


def document():
    return to_document(load_script('examples/proofs/identity.json'))


@pytest.mark.parametrize(('key', 'value'), [
    ('schema', 'future'), ('premises', {}), ('goal', 2), ('goal', 'P @ Q'),
    ('lines', []), ('lines', 'bad'), ('subproofs', []), ('subproofs', [{}]),
    ('extra', 1),
])
def test_bad_document(key, value):
    data = document()
    data[key] = value
    with pytest.raises(VerificationError):
        from_document(data)


@pytest.mark.parametrize(('key', 'value'), [
    ('number', True), ('number', -1), ('rule', 1), ('formula', 'P ->'),
    ('refs', [False]), ('refs', '1'), ('blocks', [999]), ('scope', [1]), ('extra', 1),
])
def test_bad_line(key, value):
    data = document()
    data['lines'][-1][key] = value
    with pytest.raises(VerificationError):
        from_document(data)


def test_bad_subproof():
    data = document()
    data['subproofs'][0]['conclusion'] = 999
    with pytest.raises(VerificationError, match='Unknown subproof'):
        from_document(data)


@pytest.mark.parametrize('text', ['{', '{"schema":1,"schema":2}', 'null', '[' * 2000])
def test_malformed_json(text):
    with pytest.raises(VerificationError):
        loads(text)


def test_json_size_limit(monkeypatch, tmp_path):
    monkeypatch.setattr('logos.verification.certificate.MAX_BYTES', 100)
    p = load_script('examples/proofs/identity.json')
    path = tmp_path / 'large.json'
    path.write_text('x' * 101)
    for operation in (lambda: dumps(p), lambda: loads('x' * 101),
                      lambda: load_certificate(path)):
        with pytest.raises(VerificationError, match='byte limit'):
            operation()


def test_file_errors(tmp_path):
    missing = tmp_path / 'missing' / 'proof.json'
    with pytest.raises(VerificationError, match='Cannot read'):
        load_certificate(missing)
    with pytest.raises(VerificationError, match='Cannot write'):
        save_certificate(load_script('examples/proofs/identity.json'), missing)
    bad = tmp_path / 'bad.json'
    bad.write_bytes(b'\xff')
    with pytest.raises(VerificationError, match='Cannot read'):
        load_certificate(bad)


def test_forgery_not_fixed_by_json_formatting():
    data = document()
    data['goal'] = 'Q'
    data['lines'][-1]['formula'] = 'Q'
    with pytest.raises(VerificationError, match='Invalid application'):
        loads(json.dumps(data))
