"""Persistent mathematical workspace HTTP regression tests."""

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
pytest.importorskip('sqlalchemy')
pytest.importorskip('alembic')

from fastapi.testclient import TestClient

from logos.api.app import app
from logos.storage.repository import Workspace, workspace_store

BASE = '/api/workspace/projects'


@pytest.fixture
def client(tmp_path):

    store = Workspace(tmp_path / 'workspace.sqlite3')

    app.dependency_overrides[workspace_store] = lambda: store

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(workspace_store, None)
        store.close()


def project(client, name='Mathematical Logic'):

    response = client.post(BASE, json={'name': name})

    assert response.status_code == 201, response.text

    return response.json()['id']


def test_save_and_restore(client):

    pid = project(client)
    url = f'{BASE}/{pid}/snapshots'

    response = client.post(url, json={
        'title': 'Modus ponens',
        'notes': 'Investigate implication elimination.',
        'problem': {
            'goal': 'Q',
            'premises': ['P -> Q', 'P']
        }
    })

    assert response.status_code == 201, response.text

    saved = response.json()

    restored = client.get(f"{url}/{saved['id']}")

    assert restored.status_code == 200
    assert restored.json() == saved
    assert saved['problem']['goal'] == 'Q'
    assert saved['problem']['premises'] == ['P -> Q', 'P']

    rows = client.get(
        url, params={'q': 'modus'}
    ).json()['items']

    assert len(rows) == 1
    assert rows[0]['title'] == 'Modus ponens'


def test_invalid_mathematical_problem(client):

    pid = project(client)
    url = f'{BASE}/{pid}/snapshots'

    response = client.post(url, json={
        'title': 'Invalid expression',
        'problem': {'goal': 'P ->'}
    })

    assert response.status_code == 422
    assert client.get(url).json()['items'] == []


def test_workspace_boundaries(client):

    p = project(client, 'Project A')
    q = project(client, 'Project B')

    url = f'{BASE}/{p}/snapshots'

    response = client.post(url, json={
        'title': 'Identity',
        'problem': {'goal': 'P -> P'}
    })

    assert response.status_code == 201

    sid = response.json()['id']
    other = f'{BASE}/{q}/snapshots/{sid}'

    assert client.get(other).status_code == 404
    assert client.delete(other).status_code == 404

    assert client.delete(
        f'{url}/{sid}'
    ).json() == {'deleted': True}

    assert client.get(f'{url}/{sid}').status_code == 404


def test_workspace_origin_and_validation(client):

    assert client.post(
        BASE, json={'name': '   '}
    ).status_code == 422

    assert client.post(
        BASE,
        json={'name': 'Untrusted'},
        headers={'Origin': 'https://untrusted.example'}
    ).status_code == 403

    assert client.get(BASE).json()['items'] == []


def test_workspace_routes_registered_once(monkeypatch):
    import warnings

    monkeypatch.setattr(app, 'openapi_schema', None)

    with warnings.catch_warnings():
        warnings.filterwarnings(
            'error',
            message='Duplicate Operation ID.*',
            category=UserWarning
        )
        schema = app.openapi()

    routes = {
        (path, method)
        for path, operations in schema['paths'].items()
        if path.startswith('/api/workspace/')
        for method in operations
        if method in {
            'get', 'post', 'delete', 'put',
            'patch', 'head', 'options', 'trace'
        }
    }

    base = '/api/workspace/projects'
    snapshots = base + '/{project_id}/snapshots'
    snapshot = snapshots + '/{snapshot_id}'

    expected = {
        (base, 'get'),
        (base, 'post'),
        (base + '/{project_id}/export', 'get'),
        (base + '/import', 'post'),
        (snapshots, 'get'),
        (snapshots, 'post'),
        (snapshot, 'get'),
        (snapshot, 'delete'),
        (snapshot + '/attempts', 'get'),
        (snapshot + '/attempts', 'post'),
        (snapshot + '/attempts/{job_id}', 'get'),
        (snapshot + '/attempts/{job_id}/reverify', 'post'),
    }

    assert routes == expected


def create_snapshot(client, pid, problem):
    response = client.post(
        f'{BASE}/{pid}/snapshots',
        json={
            'title': 'Mathematical experiment',
            'problem': problem
        }
    )

    assert response.status_code == 201, response.text
    return response.json()


def finish_job(client, problem):
    import time

    response = client.post('/api/jobs', json=problem)

    assert response.status_code == 202, response.text

    job_id = response.json()['id']

    for _ in range(800):
        job = client.get(
            f'/api/jobs/{job_id}'
        ).json()

        if job['state'] == 'done':
            return job

        time.sleep(0.025)

    pytest.fail('Proof job did not finish')


@pytest.mark.parametrize('problem', [
    {'goal': 'P -> P'},
    {'mode': 'fol', 'goal': 'forall x. x=x'},
    {'mode': 'pa', 'goal': '2+2=4'},
])
def test_archive_and_reverify(client, problem):

    pid = project(client)
    snapshot = create_snapshot(client, pid, problem)

    job = finish_job(client, problem)

    assert job['result']['verified']

    url = f"{BASE}/{pid}/snapshots/{snapshot['id']}/attempts"

    payload = {'job_id': job['id']}

    response = client.post(url, json=payload)

    assert response.status_code == 201, response.text

    saved = response.json()

    assert saved['status'] == 'PROVED'
    assert saved['historical_verified']
    assert saved['duration_ms'] >= 0
    assert len(saved['artifact_sha256']) == 64

    # Archival is idempotent.
    assert client.post(url, json=payload).json() == saved

    assert client.get(url).json()['items'] == [saved]

    detail = client.get(
        f"{url}/{job['id']}"
    ).json()

    assert detail['result']['certificate'] == job['result']['certificate']

    checked = client.post(
        f"{url}/{job['id']}/reverify"
    )

    assert checked.status_code == 200, checked.text

    restored = checked.json()

    assert restored['problem'] == snapshot['problem']
    assert restored['job']['result']['verified']
    assert restored['job']['result']['lean'] == 'NOT_RUN'


def test_archive_rejects_mismatched_problem(client):

    pid = project(client)

    snapshot = create_snapshot(
        client, pid, {'goal': 'P -> P'}
    )

    job = finish_job(
        client, {'goal': 'Q -> Q'}
    )

    url = f"{BASE}/{pid}/snapshots/{snapshot['id']}/attempts"

    assert client.post(
        url, json={'job_id': job['id']}
    ).status_code == 409

    assert client.get(url).json()['items'] == []

    # The browser cannot supply its own claimed proof result.
    assert client.post(url, json={
        'job_id': job['id'],
        'verified': True
    }).status_code == 422


def test_archive_unknown_result(client):

    pid = project(client)

    problem = {'goal': 'P -> P', 'depth': 0}

    snapshot = create_snapshot(client, pid, problem)
    job = finish_job(client, problem)

    assert job['result']['status'] == 'UNKNOWN'

    url = f"{BASE}/{pid}/snapshots/{snapshot['id']}/attempts"

    response = client.post(
        url,
        json={'job_id': job['id']}
    )

    assert response.status_code == 201

    saved = response.json()

    assert saved['status'] == 'UNKNOWN'
    assert not saved['historical_verified']
    assert saved['artifact_sha256'] is None

    assert client.post(
        f"{url}/{job['id']}/reverify"
    ).status_code == 409


def test_rejects_modified_archived_certificate(client):

    from sqlalchemy.orm import Session

    from logos.storage.models import Attempt

    pid = project(client)

    problem = {'goal': 'P -> P'}

    snapshot = create_snapshot(client, pid, problem)
    job = finish_job(client, problem)

    sid = snapshot['id']

    url = f'{BASE}/{pid}/snapshots/{sid}/attempts'

    assert client.post(
        url, json={'job_id': job['id']}
    ).status_code == 201

    store = app.dependency_overrides[workspace_store]()

    with Session(store.engine) as session, session.begin():
        row = session.get(Attempt, (sid, job['id']))

        result = dict(row.result)
        certificate = dict(result['certificate'])

        certificate['goal'] = 'Q'
        result['certificate'] = certificate

        row.result = result

    response = client.post(
        f"{url}/{job['id']}/reverify"
    )

    assert response.status_code == 409
    assert 'fingerprint mismatch' in response.json()['detail']



def test_http_project_portability(client):
    pid = project(client, 'Portable research')

    snapshot = create_snapshot(
        client, pid, {'goal': 'P -> P'}
    )

    job = finish_job(client, {'goal': 'P -> P'})
    assert job['result']['verified']

    url = f"{BASE}/{pid}/snapshots/{snapshot['id']}/attempts"

    assert client.post(
        url, json={'job_id': job['id']}
    ).status_code == 201

    exported = client.get(f'{BASE}/{pid}/export')

    assert exported.status_code == 200, exported.text
    assert exported.json()['format'] == 'logos-project-v1'

    imported = client.post(
        f'{BASE}/import',
        content=exported.content,
        headers={'Content-Type': 'application/json'}
    )

    assert imported.status_code == 201, imported.text

    new_pid = imported.json()['id']
    assert new_pid != pid

    restored = client.get(
        f'{BASE}/{new_pid}/snapshots'
    ).json()['items'][0]

    url = f"{BASE}/{new_pid}/snapshots/{restored['id']}/attempts"

    attempt = client.get(url).json()['items'][0]

    assert attempt['status'] == 'IMPORTED'
    assert not attempt['historical_verified']

    checked = client.post(
        f"{url}/{attempt['job_id']}/reverify"
    )

    assert checked.status_code == 200, checked.text
    assert checked.json()['job']['result']['verified']


def test_http_import_rejects_invalid_archives(client):
    before = client.get(BASE).json()

    for payload in [
        b'not JSON',
        b'{"format":"unknown"}',
        b'{"format":"logos-project-v1","format":"duplicate"}'
    ]:
        response = client.post(
            f'{BASE}/import',
            content=payload,
            headers={'Content-Type': 'application/json'}
        )

        assert response.status_code == 422

    assert client.get(BASE).json() == before


def test_http_import_resource_limits(client, monkeypatch):
    from logos.storage import portability

    monkeypatch.setattr(portability, 'MAX_BYTES', 32)

    response = client.post(
        f'{BASE}/import',
        content=iter([b'x' * 16, b'x' * 17]),
        headers={'Content-Type': 'application/json'}
    )

    assert response.status_code == 413
    assert client.get(BASE).json()['items'] == []


def test_http_portability_origin_and_content_type(client):
    assert client.post(
        f'{BASE}/import',
        content=b'{}',
        headers={'Content-Type': 'text/plain'}
    ).status_code == 415

    assert client.post(
        f'{BASE}/import',
        json={},
        headers={'Origin': 'https://untrusted.example'}
    ).status_code == 403

    assert client.get(
        f'{BASE}/missing/export'
    ).status_code == 404
