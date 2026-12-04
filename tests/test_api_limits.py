"""HTTP request-size limits and API compatibility."""

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
pytest.importorskip('sqlalchemy')
pytest.importorskip('alembic')

from fastapi.testclient import TestClient

from logos.api.app import app
from logos.api.limits import MAX_BODY


def test_oversized_json_request():

    with TestClient(app) as client:

        response = client.post(
            '/api/validate',
            content=b'x' * (MAX_BODY + 1),
            headers={'Content-Type': 'application/json'}
        )

        assert response.status_code == 413
        assert response.json()['detail'] == 'Request body too large'


def test_streamed_oversized_request():

    def chunks():

        yield b'x' * MAX_BODY
        yield b'x'

    with TestClient(app) as client:

        response = client.post(
            '/api/validate',
            content=chunks(),
            headers={'Content-Type': 'application/json'}
        )

        assert response.status_code == 413


def test_normal_mathematical_request():

    with TestClient(app) as client:

        response = client.post(
            '/api/validate',
            json={'goal': 'P -> P'}
        )

        assert response.status_code == 200
        assert response.json() == {'valid': True}


def test_body_limit_preserves_origin_protection():

    with TestClient(app) as client:

        response = client.post(
            '/api/validate',
            json={'goal': 'P -> P'},
            headers={'Origin': 'https://untrusted.example'}
        )

        assert response.status_code == 403
