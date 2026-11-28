"""Exercise actual proof subprocesses through the local HTTP API."""
import time

import pytest

pytest.importorskip('fastapi')
pytest.importorskip('httpx')
from fastapi.testclient import TestClient

from logos.api.app import app


def completed(client, payload):
    response = client.post('/api/jobs', json=payload)
    assert response.status_code == 202, response.text
    job = response.json()['id']
    for _ in range(400):
        state = client.get('/api/jobs/' + job).json()
        if state['state'] == 'done':
            return state['result']
        time.sleep(0.025)
    pytest.fail('Proof job did not complete')


@pytest.mark.parametrize(('payload', 'status'), [
    ({'goal': '(P & Q) -> (Q & P)'}, 'PROVED'),
    ({'goal': 'Q', 'premises': ['P -> Q', 'P']}, 'PROVED'),
    ({'goal': 'P -> Q'}, 'COUNTERMODEL'),
    ({'goal': 'P -> P', 'depth': 0}, 'UNKNOWN'),
    ({'goal': 'P | !P', 'strategy': 'uct'}, 'PROVED'),
    ({'mode': 'fol', 'goal': 'forall x. exists y. x=y'}, 'PROVED'),
    ({'mode': 'pa', 'goal': 'forall x. forall y. add(x,y)=add(y,x)'}, 'PROVED'),
    ({'mode': 'recursive', 'goal': 'forall x. add(zero,x)=x'}, 'UNKNOWN'),
])
def test_proof_jobs(payload, status):
    with TestClient(app) as client:
        result = completed(client, payload)
    assert result['status'] == status, result
    assert result['verified'] == (status == 'PROVED')
    assert (result['certificate'] is not None) == (status == 'PROVED')
    assert result['lean'] == 'NOT_RUN'


@pytest.mark.parametrize('payload', [
    {'goal': ''}, {'goal': 'P ->'}, {'goal': 'P', 'work': 0},
    {'goal': 'P', 'strategy': 'arbitrary'}, {'goal': 'P', 'model': '/etc/passwd'},
    {'mode': 'pa', 'goal': 'zero=zero', 'premises': ['false']},
    {'mode': 'fol', 'goal': 'P(a)', 'strategy': 'ann'},
])
def test_invalid_requests(payload):
    with TestClient(app) as client:
        assert client.post('/api/jobs', json=payload).status_code == 422


def test_health_and_origin():
    with TestClient(app) as client:
        assert client.get('/api/health').json()['status'] == 'ok'
        assert client.get('/api/jobs/no-such-job').status_code == 404
        assert client.post('/api/jobs', json={'goal': 'P'}, headers={
            'Origin': 'https://untrusted.example',
        }).status_code == 403
        assert client.get('/api/health', headers={'Host': 'evil.example'}).status_code == 400
