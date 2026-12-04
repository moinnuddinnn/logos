"""Production Studio routing and isolation regression tests."""

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')

from fastapi.testclient import TestClient

from logos.api.production import create_app


@pytest.fixture
def dist(tmp_path):

    root = tmp_path / 'dist'
    root.mkdir()

    assets = root / 'assets'
    assets.mkdir()

    (root / 'index.html').write_text(
        '<html><title>LOGOS Studio</title></html>',
        encoding='utf-8'
    )

    (assets / 'app.js').write_text(
        'console.log("LOGOS");',
        encoding='utf-8'
    )

    (root / 'private.txt').write_text(
        'Private file',
        encoding='utf-8'
    )

    return root


def test_production_frontend(dist):

    with TestClient(create_app(dist)) as client:

        response = client.get('/')

        assert response.status_code == 200
        assert 'LOGOS Studio' in response.text
        assert response.headers['cache-control'] == 'no-store'

        asset = client.get('/assets/app.js')

        assert asset.status_code == 200
        assert 'console.log' in asset.text


def test_production_mathematical_api(dist):

    with TestClient(create_app(dist)) as client:

        response = client.post(
            '/api/validate',
            json={'goal': 'P -> P'}
        )

        assert response.status_code == 200
        assert response.json() == {'valid': True}

        assert client.post(
            '/api/validate',
            json={'goal': 'P ->'}
        ).status_code == 422

        assert client.get(
            '/api/health'
        ).json()['status'] == 'ok'


def test_production_missing_resources(dist):

    with TestClient(create_app(dist)) as client:

        for path in [
            '/api/nonexistent',
            '/assets/nonexistent.js',
            '/private.txt',
            '/assets/%2e%2e/private.txt'
        ]:

            assert client.get(path).status_code == 404


def test_production_symlink_isolation(dist):

    target = dist / 'private.txt'

    (dist / 'assets' / 'link.txt').symlink_to(
        target
    )

    with TestClient(create_app(dist)) as client:

        assert client.get(
            '/assets/link.txt'
        ).status_code == 404


def test_production_security(dist, monkeypatch):

    monkeypatch.setenv(
        'LOGOS_STUDIO_PORT',
        '8765'
    )

    with TestClient(create_app(dist)) as client:

        assert client.get(
            '/',
            headers={'Host': 'evil.example'}
        ).status_code == 400

        assert client.post(
            '/api/validate',
            json={'goal': 'P -> P'},
            headers={
                'Origin': 'https://evil.example'
            }
        ).status_code == 403

        assert client.post(
            '/api/validate',
            json={'goal': 'P -> P'},
            headers={
                'Origin': 'http://127.0.0.1:8765'
            }
        ).status_code == 200


def test_missing_frontend(tmp_path):

    with pytest.raises(FileNotFoundError):
        create_app(tmp_path)
