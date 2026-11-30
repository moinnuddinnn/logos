"""Local-only HTTP adapter. Never accepts shell commands or arbitrary file paths."""
import os
import shutil
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import JSONResponse

from logos import __version__
from logos.api.jobs import Jobs, QueueFull
from logos.logic.render import render_formula
from logos.parser import parse
from logos.parser.first_order import parse_formula

app = FastAPI(title='LOGOS Studio API', version=__version__)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])
jobs = Jobs()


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


class Problem(BaseModel):
    model_config = ConfigDict(extra='forbid')
    mode: Literal['prop', 'fol', 'pa', 'recursive', 'mathlib'] = 'prop'
    goal: str = Field(min_length=1, max_length=4000)
    premises: list[str] = Field(default_factory=list, max_length=32)
    strategy: Literal['symbolic', 'ann', 'uct', 'puct', 'ann-puct', 'rl-dfs', 'rl-puct'] = 'symbolic'
    depth: int = Field(default=8, ge=0, le=16)
    work: int = Field(default=10000, ge=1, le=200000)
    simulations: int = Field(default=128, ge=1, le=1000)
    seed: int = Field(default=42, ge=0, le=2**32 - 1)
    lean: bool = False
    query: str = Field(default="", max_length=4000)
    library_timeout: int = Field(default=120, ge=30, le=180)
    candidates: int = Field(default=5, ge=1, le=10)

    @model_validator(mode='after')
    def validate_problem(self):
        if self.mode not in ('prop', 'fol') and self.premises:
            raise ValueError('Premises are supported only in propositional and first-order modes')
        if self.mode != 'prop' and self.strategy != 'symbolic':
            raise ValueError('Neural and Monte Carlo strategies are propositional only')
        parser = parse if self.mode == 'prop' else parse_formula
        if self.query.strip().startswith("-"):
            raise ValueError("Mathlib query cannot start with a hyphen")
        for i, formula in enumerate([self.goal, *self.premises]):
            label = "Goal" if i == 0 else f"Premise {i}"
            if not formula.strip() or len(formula) > 4000:
                raise ValueError(f"{label}: enter 1–4000 characters")
            try:
                parser(formula)
            except RecursionError as exc:
                raise ValueError(f"{label}: formula nesting exceeds limits") from exc
            except ValueError as exc:
                message = str(exc)
                if self.mode != 'prop' and "Expected '.'" in message:
                    message += "; use forall x. P(x) or exists x. P(x)"
                elif "Duplicate binder" in message:
                    message += "; use distinct names, such as forall x y, R(x,y)"
                elif "Numeral limit" in message:
                    message += "; individual natural-number literals must be between 0 and 60"
                elif "Arithmetic term requires an equality" in message:
                    message += "; enter an equality, such as 2 + 2 = 4"
                elif "Unexpected character ':'" in message and self.mode != 'prop':
                    message += "; typed quantifiers are not supported; use forall x, P(x)"
                elif "Unexpected character '/'" in message and self.mode != 'prop':
                    message += "; infix division is not supported"
                    if self.mode == 'mathlib':
                        message += "; use div(x,y) for natural-number division"
                elif "Unexpected" in message:
                    message += "; enter one formula per field, with assumptions in Premises"
                raise ValueError(f"{label}: {message}") from exc
        if self.mode == 'mathlib':
            from logos.library.lean import goal_source

            try:
                goal_source(self.goal)
            except ValueError as exc:
                raise ValueError(f"Goal: {exc}") from exc
        return self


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
