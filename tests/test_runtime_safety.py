"""Resource limits and proof-job lifecycle regression tests."""

import os
import sys
import time
from threading import Event

import pytest

from logos.api import jobs
from logos.api.bounded import capture


def test_subprocess_normal_output():

    code, output = capture(
        [sys.executable, '-c', 'print("LOGOS")'],
        timeout=5
    )

    assert code == 0
    assert output.strip() == 'LOGOS'


def test_subprocess_output_limit():

    code, output = capture(
        [sys.executable, '-c', 'print("x" * 100000)'],
        timeout=5,
        max_output=1024
    )

    assert code == 125
    assert 'Output limit exceeded' in output


def test_subprocess_timeout():

    code, output = capture(
        [
            sys.executable,
            '-c',
            'import time; time.sleep(10)'
        ],
        timeout=0.5
    )

    assert code == 124
    assert 'Time limit exceeded' in output


@pytest.mark.skipif(
    os.name != 'posix',
    reason='POSIX process-group cleanup test'
)
def test_descendant_holding_output_pipe():

    code, _ = capture(
        [
            sys.executable,
            '-c',
            ('import subprocess, sys; '
            'subprocess.Popen([sys.executable, "-c", '
            '"import time; time.sleep(10)"])')
        ],
        timeout=0.5
    )

    assert code == 124


@pytest.fixture
def manager():

    pool = jobs.Jobs()

    try:
        yield pool
    finally:
        pool.pool.shutdown(wait=True)


def wait_for_job(manager, job):

    deadline = time.monotonic() + 5

    while time.monotonic() < deadline:

        result = manager.get(job)

        if result['state'] == 'done':
            return result

        time.sleep(0.01)

    pytest.fail('Worker failed to reach a terminal state')


def test_unexpected_worker_failure(manager, monkeypatch):

    def fail(_request):
        raise KeyError('/private/research/path')

    monkeypatch.setattr(jobs, 'solve', fail)

    job = manager.submit({'goal': 'P'})

    result = wait_for_job(manager, job)['result']

    assert result['status'] == 'ERROR'
    assert not result['verified']
    assert result['certificate'] is None
    assert '/private/research/path' not in result['output']


def test_diagnostics_blocks_proof_jobs(manager):

    assert manager.begin_diagnostics()
    assert not manager.begin_diagnostics()

    try:
        with pytest.raises(jobs.QueueFull):
            manager.submit({'goal': 'P'})
    finally:
        manager.end_diagnostics()

    assert manager.begin_diagnostics()
    manager.end_diagnostics()


def test_active_proof_blocks_diagnostics(manager, monkeypatch):

    started = Event()
    release = Event()

    def solve(_request):

        started.set()

        assert release.wait(5)

        return {
            'status': 'UNKNOWN',
            'verified': False
        }

    monkeypatch.setattr(jobs, 'solve', solve)

    job = manager.submit({'goal': 'P'})

    try:

        assert started.wait(3)
        assert not manager.begin_diagnostics()

    finally:
        release.set()

    wait_for_job(manager, job)

    assert manager.begin_diagnostics()
    manager.end_diagnostics()


def test_executor_failure_does_not_leave_queued_job(manager):

    manager.pool.shutdown(wait=True)

    with pytest.raises(jobs.QueueFull):
        manager.submit({'goal': 'P'})

    assert manager.records == {}
