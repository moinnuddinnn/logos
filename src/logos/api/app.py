"""Local-only HTTP adapter. Never accepts shell commands or arbitrary file paths."""
import shutil
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from logos.api.jobs import Jobs, QueueFull
from logos.parser import parse
from logos.parser.first_order import parse_formula

app = FastAPI(title='LOGOS Studio API', version='0.1.0')
app.add_middleware(TrustedHostMiddleware, allowed_hosts=['127.0.0.1', 'localhost', 'testserver'])
jobs = Jobs()


@app.middleware('http')
async def local_origin(request: Request, call_next):
    origin = request.headers.get('origin')
    if origin and origin not in {'http://127.0.0.1:5173', 'http://localhost:5173',
                                 'http://127.0.0.1:8000', 'http://localhost:8000'}:
        from starlette.responses import JSONResponse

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

    @model_validator(mode='after')
    def validate_problem(self):
        if self.mode not in ('prop', 'fol') and self.premises:
            raise ValueError('Premises are supported only in propositional and first-order modes')
        if self.mode != 'prop' and self.strategy != 'symbolic':
            raise ValueError('Neural and Monte Carlo strategies are propositional only')
        parser = parse if self.mode == 'prop' else parse_formula
        for formula in [self.goal, *self.premises]:
            if not formula.strip() or len(formula) > 4000:
                raise ValueError('Formulas must contain 1–4000 characters')
            try:
                parser(formula)
            except RecursionError as exc:
                raise ValueError('Formula nesting exceeds limits') from exc
        return self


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
