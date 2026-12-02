"""Diagnostic regression tests; never open a personal workspace database."""

import json
import sys

import pytest

from logos import doctor
from logos.cli import main


def test_core_doctor(capsys):

    assert main([
        'doctor',
        '--core-only',
        '--json'
    ]) == 0

    report = json.loads(
        capsys.readouterr().out
    )

    assert report['schema'] == 1
    assert report['ok'] is True

    assert {
        row['name']
        for row in report['checks']
    } == {
        'Python runtime',
        'prop kernel',
        'fol kernel',
        'pa kernel',
        'recursive kernel'
    }

    assert all(
        row['status'] == 'PASS'
        for row in report['checks']
    )


def test_diagnostic_failure_isolated_and_redacted(
    monkeypatch,
    capsys
):

    def fail(*args, **kwargs):
        raise OSError(
            'postgresql://user:private-password@host/db'
        )

    monkeypatch.setattr(
        doctor,
        'kernel',
        fail
    )

    assert main([
        'doctor',
        '--core-only',
        '--json'
    ]) == 1

    output = capsys.readouterr().out

    assert 'private-password' not in output

    report = json.loads(output)

    assert report['ok'] is False
    assert len(report['checks']) == 5

    assert report['checks'][0]['status'] == 'PASS'

    assert all(
        row['status'] == 'FAIL'
        for row in report['checks'][1:]
    )


def test_timeout_is_reported(tmp_path):

    result = doctor.probe(
        'slow',
        lambda: doctor.process(
            [
                sys.executable,
                '-c',
                'import time; time.sleep(10)'
            ],
            tmp_path,
            timeout=0.1
        )
    )

    assert result.status == 'FAIL'
    assert result.detail == 'Diagnostic timed out'


def test_optional_presence(tmp_path):

    path = tmp_path / 'model.npz'

    assert doctor.presence(path)[0] == 'SKIP'

    path.write_bytes(b'not a checkpoint')

    assert doctor.presence(path)[0] == 'PRESENT'


def test_configuration_conflict(monkeypatch):

    monkeypatch.setenv(
        'LOGOS_WORKSPACE_URL',
        'postgresql+psycopg://secret@host/db'
    )

    monkeypatch.setenv(
        'LOGOS_WORKSPACE_DB',
        '/unused.sqlite3'
    )

    assert doctor.postgres_configuration()[0] == 'FAIL'


@pytest.mark.parametrize(
    'value',
    ['0', '-1', '65536', 'localhost']
)
def test_invalid_api_port(value):

    with pytest.raises(SystemExit) as exc:
        main([
            'doctor',
            '--api-port',
            value
        ])

    assert exc.value.code == 2


def test_storage_check_uses_temporary_database(
    tmp_path,
    monkeypatch
):

    pytest.importorskip('sqlalchemy')
    pytest.importorskip('alembic')
    pytest.importorskip('logos.storage')

    personal = tmp_path / 'personal.sqlite3'

    monkeypatch.setenv(
        'LOGOS_WORKSPACE_DB',
        str(personal)
    )

    monkeypatch.setenv(
        'LOGOS_WORKSPACE_URL',
        'postgresql+psycopg://unused.invalid/db'
    )

    assert doctor.storage_check()[0] == 'PASS'

    assert not personal.exists()
