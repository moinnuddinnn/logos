# LOGOS

A neuro-symbolic automated theorem proving framework. The symbolic proof checker will determine validity; learned models will eventually guide proof search.

## Quick start

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
logos info
logos parse 'P -> Q -> R' --tree --atoms
logos tokenize '(P -> Q) & (Q -> R) -> (P -> R)'
logos evaluate '((P -> Q) & P) -> Q'
logos truth-table 'P -> Q'
logos entails 'Q' --premise 'P' --premise 'P -> Q'
python -m pytest --cov=logos --cov-report=term-missing
ruff check .
```

## Current milestone

Block 3: classical propositional semantics, including Boolean evaluation, streamed truth tables, validity, satisfiability and countermodels for semantic entailment. Formal proof construction and neural training are not yet implemented. See [parser grammar](docs/parser.md) and [semantics](docs/semantics.md).

## Roadmap

1. Foundation and tokenizer
2. Immutable syntax trees and precedence-aware parser
3. Evaluation, truth tables and countermodels
4. Logical equivalence and normal forms
5. Natural deduction and independent proof verification
6. Symbolic proof search
7. Dataset generation and neural rule ranking
8. Neural-guided search and benchmarks
9. First-order logic, arithmetic and Lean 4 integration

See [architecture](docs/architecture.md).
