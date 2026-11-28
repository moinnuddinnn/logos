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
logos equivalent 'P -> Q' '!P | Q'
logos normalize 'P | (Q & R)' --form cnf
logos simplify 'P | !P'
logos rules
logos deduce examples/proofs/cases.json --certificate /tmp/logos-cases.json
logos verify /tmp/logos-cases.json --goal R --premise 'P | Q' --premise 'P -> R' --premise 'Q -> R'
logos prove '(P & Q) -> (Q & P)'
logos prove 'P | !P' --certificate /tmp/logos-lem.json
logos verify /tmp/logos-lem.json --goal 'P | !P' --theorem
python -m pytest --cov=logos --cov-report=term-missing
ruff check .
```

## Current milestone

Block 7: bounded automated symbolic proof search with forward and backward chaining, case splitting, classical reductio, iterative deepening, countermodels and independent proof verification. See [proof search](docs/search.md). See [verification](docs/verification.md), [natural deduction](docs/deduction.md), [normal forms](docs/normal-forms.md), [parser grammar](docs/parser.md) and [semantics](docs/semantics.md). Neural training is not yet implemented; the symbolic search is heuristic and may return UNKNOWN.

## Roadmap

1. Foundation and tokenizer
2. Immutable syntax trees and precedence-aware parser
3. Evaluation, truth tables and countermodels
4. Logical equivalence and normal forms
5. Natural deduction
6. Independent proof verification
7. Symbolic proof search
8. Dataset generation and neural rule ranking
9. Neural-guided search and benchmarks
10. First-order logic, arithmetic and Lean 4 integration

See [architecture](docs/architecture.md).
