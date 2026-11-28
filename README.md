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
python -m pytest --cov=logos --cov-report=term-missing
ruff check .
```

## Current milestone

Block 2: immutable propositional syntax trees and recursive descent parser, in addition to the tokenizer and CLI. No theorem proving or neural training is implemented yet. ASCII and Unicode operators are supported. See [parser grammar](docs/parser.md).

## Roadmap

1. Foundation and tokenizer
2. Immutable syntax trees and precedence-aware parser
3. Evaluation, truth tables, equivalence and countermodels
4. Natural deduction and independent proof verification
5. Symbolic proof search
6. Dataset generation and neural rule ranking
7. Neural-guided search and benchmarks
8. First-order logic, arithmetic and Lean 4 integration

See [architecture](docs/architecture.md).
