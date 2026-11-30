"""Shared mathematical problem validation."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from logos.parser import parse
from logos.parser.first_order import parse_formula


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
