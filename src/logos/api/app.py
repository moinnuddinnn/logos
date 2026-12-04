"""Local-only HTTP adapter. Never accepts shell commands or arbitrary file paths."""
import os
import shutil
from pathlib import Path

from alembic.util.exc import CommandError
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse

from logos import __version__
from logos.api.diagnostics import router as diagnostics_router
from logos.api.jobs import Jobs, QueueFull
from logos.api.limits import BodyLimit
from logos.api.problem import Problem
from logos.api.workspace import router as workspace_router
from logos.logic.render import render_formula
from logos.storage.repository import WorkspaceConfigurationError

app = FastAPI(title='LOGOS Studio API', version=__version__)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])
jobs = Jobs()
app.state.jobs = jobs
app.include_router(workspace_router)
app.include_router(diagnostics_router)
app.add_middleware(BodyLimit)


@app.exception_handler(WorkspaceConfigurationError)
@app.exception_handler(SQLAlchemyError)
@app.exception_handler(CommandError)
async def database_error(_request: Request, _exc: Exception):
    return JSONResponse(
        {'detail': 'Workspace database unavailable. Check local storage and migrations.'},
        status_code=503
    )




@app.middleware('http')
async def local_origin(request: Request, call_next):
    origin = request.headers.get('origin')
    allowed = {'http://127.0.0.1:5173', 'http://localhost:5173',
               'http://127.0.0.1:8000', 'http://localhost:8000'}
    # Permit the explicitly configured local frontend, including isolated E2E runs.
    port = os.environ.get('LOGOS_STUDIO_PORT', '')
    if port.isascii() and port.isdecimal() and len(port) <= 5 and 1 <= int(port) <= 65535:
        allowed.add(f'http://127.0.0.1:{int(port)}')
    if origin and origin not in allowed:
        return JSONResponse({'detail': 'Origin not allowed'}, status_code=403)
    return await call_next(request)


@app.exception_handler(RequestValidationError)
async def validation_error(_request: Request, exc: RequestValidationError):
    """Return readable messages rather than echoing the submitted proof problem."""
    return JSONResponse({'detail': [
        {'loc': list(error['loc']), 'msg': error['msg']}
        for error in exc.errors()
    ]}, status_code=422)


@app.post('/api/validate')
def validate(problem: Problem):
    return {'valid': bool(problem.goal)}


@app.post('/api/preview')
def preview(problem: Problem):
    try:
        rendered = render_formula(problem.goal, problem.mode)
    except RecursionError:
        rendered = None
    return {'valid': True, 'rendered': rendered}


@app.get('/api/health')
def health():
    return {'status': 'ok', 'lean': bool(shutil.which('lean')),
            'ann': Path('runs/ann-v1/model.npz').is_file(),
            'rl': Path('runs/rl-v1/model.npz').is_file(),
            'mathlib_index': Path('runs/mathlib/nat.jsonl').is_file()}


@app.post('/api/jobs', status_code=202)
def submit(problem: Problem):
    try:
        return {'id': jobs.submit(problem.model_dump())}
    except QueueFull as exc:
        raise HTTPException(429, str(exc)) from exc


@app.get('/api/jobs/{job}')
def get_job(job: str):
    record = jobs.get(job)
    if record is None:
        raise HTTPException(404, 'Job not found or expired')
    return record
