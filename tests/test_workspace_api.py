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
        (snapshots, 'get'),
        (snapshots, 'post'),
        (snapshot, 'get'),
        (snapshot, 'delete'),
    }

    assert routes == expected
