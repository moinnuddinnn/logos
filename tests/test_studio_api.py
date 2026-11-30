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


@pytest.mark.parametrize(('payload', 'message'), [
    ({'mode': 'fol', 'goal': '(forall x P(x))'}, 'use forall x. P(x)'),
    ({'mode': 'fol', 'goal': 'forall x. P(x)\nP(a)'}, 'one formula per field'),
    ({'mode': 'fol', 'goal': 'Q(a)', 'premises': ['P(a', 'Q(a)']}, 'Premise 1:'),
    ({'mode': 'mathlib', 'goal': 'P(zero)'}, 'Unsupported natural-number symbol'),
])
def test_readable_diagnostics(payload, message):
    with TestClient(app) as client:
        for endpoint in ('validate', 'jobs'):
            response = client.post('/api/' + endpoint, json=payload)
            assert response.status_code == 422
            detail = response.json()['detail'][0]
            assert message in detail['msg']
            assert 'input' not in detail
            assert 'ctx' not in detail


def test_corrected_quantified_examples():
    with TestClient(app) as client:
        for payload in (
            {'mode': 'fol', 'goal': '(forall x. (P(x) & Q(x))) -> (forall x. (Q(x) & P(x)))'},
            {'mode': 'fol', 'goal': 'Q(a)', 'premises': ['forall x. (P(x) -> Q(x))', 'P(a)']},
        ):
            assert client.post('/api/validate', json=payload).json() == {'valid': True}
            assert completed(client, payload)['verified']


def test_library_hint():
    from logos.api.jobs import library_query

    assert library_query('Prime(succ(succ(zero)))', '') == 'Nat.prime_two'
    assert library_query(' Prime( succ(succ(zero)) ) ', '') == 'Nat.prime_two'
    assert library_query('Prime(succ(succ(zero)))', '  Nat.prime_two  ') == 'Nat.prime_two'
    assert library_query('Prime(zero)', '') == ''
    assert library_query('Prime(succ(succ(zero)))', 'other') == 'other'


def test_library_job_configuration(monkeypatch):
    from logos.api import jobs as backend

    calls = []

    def invoke(args, timeout=90):
        calls.append((args, timeout))
        return 3, '{"status":"UNKNOWN","attempts":[]}'

    monkeypatch.setattr(backend, 'invoke', invoke)
    with TestClient(app) as client:
        result = completed(client, {'mode': 'mathlib', 'goal': 'Prime(succ(succ(zero)))',
                                    'library_timeout': 150, 'candidates': 7})
    assert result['status'] == 'UNKNOWN' and not result['verified']
    args, timeout = calls[0]
    assert args[args.index('--query') + 1] == 'Nat.prime_two'
    assert args[args.index('--timeout') + 1] == '150'
    assert args[args.index('--top-k') + 1] == '7'
    assert timeout == 165



def test_configured_studio_origin(monkeypatch):
    origin = 'http://127.0.0.1:43891'
    payload = {'goal': 'P -> P'}
    monkeypatch.delenv('LOGOS_STUDIO_PORT', raising=False)
    with TestClient(app) as client:
        response = client.post('/api/validate', json=payload, headers={'Origin': origin})
        assert response.status_code == 403
        monkeypatch.setenv('LOGOS_STUDIO_PORT', '43891')
        response = client.post('/api/validate', json=payload, headers={'Origin': origin})
        assert response.status_code == 200
        assert response.json() == {'valid': True}
        response = client.post('/api/jobs', json=payload, headers={'Origin': origin})
        assert response.status_code == 202
        for other in ('http://127.0.0.1:43892', 'https://evil.example', 'null',
                      'http://127.0.0.1.evil.example:43891'):
            response = client.post('/api/validate', json=payload, headers={'Origin': other})
            assert response.status_code == 403
        monkeypatch.setenv('LOGOS_STUDIO_PORT', '43891@evil.example')
        response = client.post('/api/validate', json=payload, headers={'Origin': origin})
        assert response.status_code == 403


@pytest.mark.parametrize('payload', [
    {'mode': 'fol', 'goal': '∀ x y, x=x'},
    {'mode': 'pa', 'goal': '∀ x y, add(x,y)=add(y,x)'},
])
def test_grouped_quantifier_jobs(payload):
    with TestClient(app) as client:
        assert client.post('/api/validate', json=payload).json() == {'valid': True}
        result = completed(client, payload)
    assert result['status'] == 'PROVED', result
    assert result['verified']


@pytest.mark.parametrize('payload', [
    {'mode': 'pa', 'goal': '2 + 2 = 4'},
    {'mode': 'pa', 'goal': '∀ x y, x+y=y+x'},
    {'mode': 'recursive', 'goal': '∀ x, x+0=x'},
    {'mode': 'fol', 'goal': 'P(2)', 'premises': ['P(succ(succ(zero)))']},
])
def test_arithmetic_notation_jobs(payload):
    with TestClient(app) as client:
        assert client.post('/api/validate', json=payload).json() == {'valid': True}
        result = completed(client, payload)
    assert result['status'] == 'PROVED', result
    assert result['verified'] and result['certificate'] is not None


def test_arithmetic_mathlib_notation():
    from logos.api.jobs import library_query
    from logos.library.lean import goal_source

    assert library_query('Prime(2)', '') == 'Nat.prime_two'

    assert goal_source('∀ x y, x+y=y+x') == goal_source(
        'forall x. forall y. add(x,y)=add(y,x)'
    )


def test_ast_preview():
    with TestClient(app) as client:
        response = client.post(
            '/api/preview',
            json={'mode': 'pa', 'goal': '2+2=4'},
        )

        assert response.status_code == 200, response.text

        assert response.json() == {
            'valid': True,
            'rendered': {
                'unicode': '2 + 2 = 4',
                'latex': '2 + 2 = 4',
            },
        }

        assert client.post(
            '/api/preview',
            json={'mode': 'pa', 'goal': '2+'},
        ).status_code == 422

        assert client.post(
            '/api/preview',
            json={'goal': 'P'},
            headers={'Origin': 'https://untrusted.example'},
        ).status_code == 403


def test_proof_rendering_sidecar():
    with TestClient(app) as client:
        result = completed(client, {
            'mode': 'pa',
            'goal': '2+2=4',
        })

    assert result['status'] == 'PROVED'
    assert result['verified']

    certificate = result['certificate']

    assert 'succ(' in certificate['goal']

    assert result['rendered'][certificate['proof']['formula']] == '2 + 2 = 4'


@pytest.mark.parametrize(('mode', 'goal', 'hint'), [
    ('fol', '∀ x x, P(x)', 'use distinct names'),
    ('pa', '1000=1000', 'between 0 and 60'),
    ('pa', '2+2', 'enter an equality'),
    ('pa', 'forall x : Nat, x=x', 'typed quantifiers are not supported'),
    ('pa', '1/2=0', 'infix division is not supported'),
    ('mathlib', '1/2=0', 'use div(x,y)'),
])
def test_intelligent_mathematical_diagnostics(mode, goal, hint):
    with TestClient(app) as client:
        response = client.post(
            '/api/preview',
            json={'mode': mode, 'goal': goal},
        )

    assert response.status_code == 422
    assert hint in response.json()['detail'][0]['msg']
