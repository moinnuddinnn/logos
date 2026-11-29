# LOGOS
![License](https://img.shields.io/github/license/moinnuddinnn/logos)
![Release](https://img.shields.io/github/v/release/moinnuddinnn/logos?include_prereleases)
![LOGOS CI](https://github.com/moinnuddinnn/logos/actions/workflows/ci.yml/badge.svg)
![Studio CI](https://github.com/moinnuddinnn/logos/actions/workflows/studio.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![React](https://img.shields.io/badge/React-19-61DAFB)
![Lean](https://img.shields.io/badge/Lean-4.19.0-purple)
![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen)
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
logos dataset-generate --count 100 --seed 42 --output datasets/generated/demo
logos dataset-check datasets/generated/demo
logos encode 'Q' --premise 'P -> Q' --premise P
logos dataset-encode datasets/generated/demo --output datasets/generated/demo-encoded
python -m pytest --cov=logos --cov-report=term-missing
ruff check .
```

## Current milestone

Block 21: interactive terminal theorem workspace with automatic and manual
proofs, certificate checks, neural recommendations and benchmark report inspection.
Run `logos workspace` or `logos workspace --script examples/workspace/demo.txt`.
See [workspace guide](docs/workspace.md). Block 20 provides fresh semantic
benchmarks, paired multi-seed evaluation and exact-state inference caching. Propositional search supports symbolic DFS, supervised ANN,
UCT, PUCT and learned actor guidance. First-order, arithmetic and Mathlib backends
are separate. Search is bounded and may return UNKNOWN; proof acceptance remains
independent of learned guidance. See [scientific benchmarking](docs/benchmark.md).
Neural training is optional (`pip install -e ".[dev,ann]"`).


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

### Neural-guided proof search (Block 12)

```bash
logos prove 'P | !P' --model runs/ann-v1/model.npz --trace runs/search-trace.json
logos search-benchmark datasets/generated/v1 --model runs/ann-v1/model.npz --count 500
```

An optional ANN changes the ordering of candidate actions, not the proof calculus or
verification criteria. See [search guidance](docs/guided_search.md) for the experimental
limitations and the trace format.

### Block 13: Monte Carlo theorem search

Use `logos mcts-prove 'P | !P' --strategy uct` for unguided MCTS or supply
`--model runs/ann-v1/model.npz` for neural PUCT. See [MCTS documentation](docs/mcts.md)
for budgets, root diagnostics, benchmark results and limitations.

## Reinforcement learning

Block 14 adds a verified episodic proof environment and NumPy actor/value
networks, trained from proof outcomes. See [reinforcement learning](docs/rl.md)
for commands, experimental results and limitations. Install `.[dev,ann]`.

## Block 15: First-order syntax

```sh
logos fol-parse 'forall x. (P(x) -> Q(x))' --tree --symbols
logos fol-alpha 'forall x. P(x)' 'forall y. P(y)'
logos fol-substitute 'forall y. R(?x,y)' --var x --term '?y'
```

See [first-order logic](docs/first_order.md) for the grammar, binding conventions,
alpha equivalence, capture-avoiding substitution and syntax conventions. The
existing neural prover is propositional; Block 16 adds separate quantified search.

## Block 16: Quantified proof search and unification

```sh
logos fol-unify 'f(?x,a)' 'f(b,?y)'
logos fol-prove 'Q(a)' --premise 'forall x. P(x) -> Q(x)' --premise 'P(a)'
logos fol-prove 'forall x. x=x' --certificate /tmp/fol-proof.json
logos fol-verify /tmp/fol-proof.json --goal 'forall x. x=x' --theorem
```

See [quantified proof search](docs/fol_proof.md) for the independent first-order
kernel, equality, eigenparameter restrictions, unification, and bounded search.

### Block 17 — Peano arithmetic

```sh
logos pa-axioms
logos pa-prove 'forall x. forall y. add(x,y)=add(y,x)' --certificate /tmp/pa.json
logos pa-verify /tmp/pa.json --goal 'forall x. forall y. add(x,y)=add(y,x)'
```

Proof-producing arithmetic rewriting, induction and theory-relative certificate
checking are documented in [docs/arithmetic.md](docs/arithmetic.md).

### Lean 4 verification (Block 18)

Export checked derivations with `logos lean-export CERT.json --kind prop --output Proof.lean`
(or `--kind fol`, `pa`, `recursive`). Use `logos lean-verify CERT.json --kind prop` to
translate and run Lean. The Python-only installation does not require Lean; external
checks use the pinned toolchain in `lean-toolchain`. See [the Lean bridge guide](docs/lean.md).

### Block 19: Mathlib integration

The library backend retrieves formal theorem metadata, supports lexical premise
selection and optional neural reranking, and attempts Lean-checked single-lemma
proofs of closed Nat formulas. See [Mathlib integration](docs/mathlib.md) for setup,
commands, examples, trust boundaries and evaluation. Run `lake update` and
`lake exe cache get` with the pinned Lean toolchain before external tests.

### Block 20: Scientific benchmarking

```sh
logos benchmark-generate --count 50 --seed 2026 --exclude-dataset datasets/generated/v1 --output runs/benchmarks/fresh.json
logos benchmark-run runs/benchmarks/fresh.json --ann-model runs/ann-v1/model.npz --rl-model runs/rl-v1/model.npz --seeds 42 43 44 --simulations 64 --max-states 2000 --output runs/benchmarks/fresh-report.json
```

See [benchmark methodology](docs/benchmark.md) for paired results, cache
ablation, allocation profiling and limitations.

## LOGOS Studio (graphical workspace)

Block 22 adds an optional React/TypeScript frontend with a FastAPI bridge to the
existing theorem prover. See [Studio setup, launch, API and limitations](docs/studio.md).
