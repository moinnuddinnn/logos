"""Graphical diagnostics API regression tests."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
pytest.importorskip('sqlalchemy')
pytest.importorskip('alembic')

from fastapi import HTTPException
from fastapi.testclient import TestClient

from logos.api import diagnostics
from logos.api.app import app


@pytest.fixture
def client(monkeypatch):

    monkeypatch.setattr(
        diagnostics,
        'runner',
        diagnostics.DiagnosticRunner(cooldown=0)
    )

    with TestClient(app) as test_client:
        yield test_client


def fake_report():

    return {
        'schema': 1,
        'version': '0.3.0',
        'ok': True,
        'checks': [{
            'name': 'Test component',
            'status': 'PASS',
            'detail': 'Test completed',
            'duration_ms': 1
        }]
    }


def test_real_core_diagnostics(client):

    response = client.post(
        '/api/diagnostics',
        json={'profile': 'core'}
    )

    assert response.status_code == 200, response.text

    report = response.json()

    assert report['schema'] == 1
    assert report['profile'] == 'core'
    assert report['ok']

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


@pytest.mark.parametrize('payload', [
    {'profile': 'mathlib'},
    {'profile': 'core', 'root': '/tmp'},
    {'profile': 'core', 'command': 'arbitrary'},
    {'profile': 'core', 'api_port': 8000}
])
def test_invalid_diagnostic_requests(client, payload):

    assert client.post(
        '/api/diagnostics',
        json=payload
    ).status_code == 422


def test_diagnostics_origin(client):

    response = client.post(
        '/api/diagnostics',
        json={'profile': 'core'},
        headers={'Origin': 'https://untrusted.example'}
    )

    assert response.status_code == 403


def test_environment_report(client, monkeypatch):

    def diagnose(root, *, core_only):

        assert root.is_dir()
        assert not core_only

        report = fake_report()

        report['ok'] = False
        report['checks'][0]['status'] = 'FAIL'

        return report

    monkeypatch.setattr(
        diagnostics.doctor,
        'diagnose',
        diagnose
    )

    response = client.post(
        '/api/diagnostics',
        json={'profile': 'environment'}
    )

    assert response.status_code == 200

    report = response.json()

    assert not report['ok']
    assert report['profile'] == 'environment'
    assert report['checks'][-1]['name'] == 'Compiled Studio'


def test_concurrent_diagnostics(monkeypatch):

    started = Event()
    release = Event()

    def diagnose(*args, **kwargs):

        started.set()

        assert release.wait(5)

        return fake_report()

    monkeypatch.setattr(
        diagnostics.doctor,
        'diagnose',
        diagnose
    )

    runner = diagnostics.DiagnosticRunner(cooldown=0)

    with ThreadPoolExecutor(max_workers=1) as pool:

        future = pool.submit(runner.run, 'core')

        try:

            assert started.wait(3)

            with pytest.raises(HTTPException) as exc:
                runner.run('core')

            assert exc.value.status_code == 429

        finally:
            release.set()

        assert future.result(timeout=5)['ok']

    # Ensure the lock was released.
    assert runner.run('core')['ok']


def test_diagnostic_cooldown(monkeypatch):

    monkeypatch.setattr(
        diagnostics.doctor,
        'diagnose',
        lambda *args, **kwargs: fake_report()
    )

    runner = diagnostics.DiagnosticRunner(cooldown=5)

    assert runner.run('core')['ok']

    with pytest.raises(HTTPException) as exc:
        runner.run('core')

    assert exc.value.status_code == 429
