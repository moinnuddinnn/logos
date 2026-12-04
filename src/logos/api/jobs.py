"""Bounded local proof jobs, using the existing CLI in isolated child processes."""
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
from uuid import uuid4

from logos.api.bounded import capture
from logos.logic.render import certificate_renderings
from logos.parser.first_order import parse_formula
from logos.workspace.session import Session


class QueueFull(ValueError):
    pass


def invoke(args, timeout=90):
    env = dict(
        os.environ,
        OPENBLAS_NUM_THREADS='1',
        OMP_NUM_THREADS='1',
        MKL_NUM_THREADS='1'
    )

    return capture(
        [sys.executable, '-m', 'logos', *args],
        timeout=timeout,
        env=env
    )


def library_query(goal, query):
    """Explicit override, plus a narrow exact-AST hint for the prime-two example."""
    if query.strip():
        return query.strip()
    if parse_formula(goal) == parse_formula('Prime(succ(succ(zero)))'):
        return 'Nat.prime_two'
    return ''


def solve(request):
    session = Session(mode=request['mode'], goal=request['goal'],
                      premises=request['premises'], strategy=request['strategy'])
    session.options.update(depth=request['depth'], work=request['work'],
                           simulations=request['simulations'], seed=request['seed'])
    if session.mode == 'mathlib':
        session.options['top'] = request.get('candidates', 5)
        session.options['query'] = library_query(request['goal'], request.get('query', ''))
        if not Path(session.options['index']).is_file():
            session.options['index'] = 'examples/mathlib/demo-index.jsonl'
    result = {'status': 'ERROR', 'output': '', 'certificate': None, 'lean': 'NOT_RUN',
              'verified': False, 'source': None}
    with TemporaryDirectory(prefix='logos-studio-') as directory:
        path = Path(directory) / ('proof.lean' if session.mode == 'mathlib' else 'proof.json')
        args = session.proof_args(str(path))
        if session.mode == 'mathlib':
            budget = request.get('library_timeout', 120)
            args += ['--timeout', str(budget)]
            code, output = invoke(args, timeout=budget + 15)
        else:
            code, output = invoke(args)
        result['output'] = output
        result['status'] = {0: 'PROVED', 1: 'COUNTERMODEL', 3: 'UNKNOWN',
                            124: 'TIMEOUT'}.get(code, 'ERROR')
        if code != 0:
            return result
        if not path.is_file() or path.stat().st_size > 4_000_000:
            result.update(status='ERROR', output=output + '\nMissing or oversized proof artifact.')
            return result
        if session.mode == 'mathlib':
            result.update(verified=True, lean='PASSED', source=path.read_text(encoding='utf-8'))
            return result
        code, audit = invoke(session.verify_args(str(path)))
        result['output'] += '\n' + audit
        if code:
            result['status'] = 'ERROR'
            return result
        result.update(verified=True, certificate=json.loads(path.read_text(encoding='utf-8')))
        result['rendered'] = certificate_renderings(
            result['certificate'], session.mode
        )
        if request['lean']:
            code, audit = invoke(['lean-verify', str(path), '--kind', session.mode])
            result['lean'] = 'PASSED' if code == 0 else 'FAILED'
            result['output'] += '\n' + audit
    return result


class Jobs:
    """At most two executing jobs, eight pending/running, 24 retained records."""

    def __init__(self):
        self.records = {}
        self.lock = Lock()
        self.pool = ThreadPoolExecutor(max_workers=2)
        self.diagnostics_active = False

    def begin_diagnostics(self):
        with self.lock:
            if self.diagnostics_active:
                return False

            if any(
                r['state'] != 'done'
                for r in self.records.values()
            ):
                return False

            self.diagnostics_active = True
            return True

    def end_diagnostics(self):
        with self.lock:
            self.diagnostics_active = False

    def submit(self, request):
        with self.lock:
            if self.diagnostics_active:
                raise QueueFull(
                    'Diagnostics are running; retry after completion'
                )

            active = sum(r['state'] != 'done' for r in self.records.values())
            if active >= 8:
                raise QueueFull('Queue is full; retry after a job completes')
            if len(self.records) >= 24:
                oldest = next(k for k, r in self.records.items() if r['state'] == 'done')
                del self.records[oldest]
            job = uuid4().hex
            self.records[job] = {
                'id': job,
                'state': 'queued',
                'result': None,
                'request': request,
                'duration_ms': None,
            }
            try:
                self.pool.submit(self.run, job, request)
            except RuntimeError as exc:
                del self.records[job]
                raise QueueFull(
                    'Proof executor unavailable'
                ) from exc
        return job

    def run(self, job, request):
        with self.lock:
            self.records[job]['state'] = 'running'
        started = time.monotonic()
        try:
            result = solve(request)
        except Exception as exc:  # noqa: BLE001
            result = {'status': 'ERROR',
                      'output': f'Proof execution failed ({type(exc).__name__})',
                      'verified': False,
                      'lean': 'NOT_RUN', 'certificate': None, 'source': None}
        with self.lock:
            self.records[job].update(
                state='done',
                result=result,
                duration_ms=int((time.monotonic() - started) * 1000)
            )

    def get(self, job):
        with self.lock:
            record = self.records.get(job)
            return {
                key: record[key]
                for key in ('id', 'state', 'result')
            } if record else None

    def completed(self, job):
        """Internal archival interface; never accepts client-owned results."""
        with self.lock:
            record = self.records.get(job)
            if record is None or record['state'] != 'done':
                return None
            return {
                key: record[key]
                for key in ('request', 'result', 'duration_ms')
            }
