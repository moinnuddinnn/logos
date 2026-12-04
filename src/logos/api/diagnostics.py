"""Bounded local diagnostics shared by development and production Studio."""

from dataclasses import asdict
from pathlib import Path
from threading import Lock
from time import monotonic
from typing import Literal

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict

from logos import doctor


class DiagnosticRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    profile: Literal['core', 'environment'] = 'core'


def compiled_frontend(root):

    packaged = Path(__file__).resolve().parents[1] / 'studio_dist'

    for folder in (packaged, root / 'studio' / 'dist'):

        if (folder / 'index.html').is_file() and (folder / 'assets').is_dir():

            return (
                'PRESENT',
                'Compiled frontend detected in a standard location'
            )

    return (
        'SKIP',
        'No compiled frontend detected in standard locations'
    )


class DiagnosticRunner:

    def __init__(self, cooldown=5):

        self.lock = Lock()
        self.cooldown = cooldown
        self.finished = None

    def run(self, profile):

        if not self.lock.acquire(blocking=False):

            raise HTTPException(
                429, 'Diagnostics already running'
            )

        try:

            if self.finished is not None and monotonic() - self.finished < self.cooldown:

                raise HTTPException(
                    429,
                    'Wait five seconds before running diagnostics again'
                )

            try:

                root = Path.cwd()

                report = doctor.diagnose(
                    root,
                    core_only=profile == 'core'
                )

                if profile == 'environment':

                    item = doctor.probe(
                        'Compiled Studio',
                        lambda: compiled_frontend(root)
                    )

                    report['checks'].append(asdict(item))

                    report['ok'] = (
                        report['ok'] and item.status != 'FAIL'
                    )

                return {
                    **report,
                    'profile': profile
                }

            finally:
                self.finished = monotonic()

        finally:
            self.lock.release()


runner = DiagnosticRunner()

router = APIRouter(
    prefix='/api',
    tags=['diagnostics']
)


@router.post('/diagnostics')
def run_diagnostics(payload: DiagnosticRequest, request: Request):

    jobs = request.app.state.jobs

    if not jobs.begin_diagnostics():
        raise HTTPException(
            429,
            'Finish active proof jobs or diagnostics before retrying'
        )

    try:
        return runner.run(payload.profile)
    finally:
        jobs.end_diagnostics()
