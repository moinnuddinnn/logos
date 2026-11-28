# Mathlib integration (Block 19)

## Setup

Mathlib is pinned to `v4.19.0`, matching `lean-toolchain`. From the repository root,
install elan if necessary, run `lake update` and `lake exe cache get`. Commit the
resulting `lake-manifest.json` to lock transitive dependencies. The cache is a large
network download; it is not included in the archive. The original certificate bridge
still imports only Lean and can run independently of Mathlib.

## Retrieve real metadata

```sh
mkdir -p runs/mathlib
logos mathlib-index --prefix Nat --limit 20000 --output runs/mathlib/nat.jsonl
logos mathlib-search 'addition commutativity' --index runs/mathlib/nat.jsonl
logos mathlib-inspect Nat.add_comm --index runs/mathlib/nat.jsonl
```

The extractor imports Mathlib using `lake env lean`, enumerates theorem declarations
in the environment, and pretty-prints their types. It filters by namespace and bounds
the number of rows. This includes core Lean declarations imported by Mathlib. It
is not a source-file crawler or a complete index of all Mathlib declarations.
Names outside the supported ASCII identifier grammar and excessively long types
are skipped. Enumeration order before the limit is Lean's environment order;
JSONL output is sorted by name. Each row contains `name` and `statement`.
Metadata is untrusted and used for retrieval only, never as a mathematical axiom.

## Retrieval and optional neural reranking

A BM25-style lexical score uses tokens from names (tripled weight) and statement
types, with mathematical aliases for common operations. The top 100 lexical
candidates (or fewer if unavailable) can be reranked by a six-feature, 16-hidden-unit,
two-logit NumPy MLP. Features include normalized lexical score and token overlap
with name and statement. It learns binary relevance from labelled queries and
up to ten retrieved negatives per query. Unlabelled candidates are treated as
negatives for training, not as mathematical impossibilities. The ranker has 146
parameters and is separate from the propositional ANN and RL policy.

```sh
logos mathlib-train examples/mathlib/train.jsonl \
  --index examples/mathlib/demo-index.jsonl --output runs/mathlib/ranker.json
logos mathlib-benchmark examples/mathlib/eval.jsonl \
  --index examples/mathlib/demo-index.jsonl --ranker runs/mathlib/ranker.json --top-k 3
```

The demo index is **hand-authored illustrative metadata**, not an extraction of the
installed environment. The labelled train/eval files are tiny disjoint query sets,
not a scientific test of generalization. The report shows mean reciprocal rank,
mean recall and hit rate, with the lexical baseline and optional neural model.
For a genuine experiment use a larger real index, independently labelled queries,
and separate training and evaluation sets with no theorem/template leakage.
The ranker does not currently influence the internal PA, FOL, MCTS or RL search engines.

## Library-assisted proof search

```sh
logos mathlib-prove 'Prime(succ(succ(zero)))' \
  --query 'Nat.prime_two' --index runs/mathlib/nat.jsonl --top-k 5 \
  --output runs/mathlib/PrimeTwo.lean
lake env lean runs/mathlib/PrimeTwo.lean
```

Only closed first-order formulas over natural numbers are accepted. Allowed
functions: zero, succ, add, mul, sub, div, mod, pow, gcd, factorial. Allowed
predicates: Prime, Coprime, Le, Lt, Dvd. Equality, Boolean constants, connectives
and quantifiers are also supported. Variables must be bound. Arithmetic operations
have Lean Nat semantics (including truncated subtraction and total division).
Retrieval text is separate from the goal and is never spliced into Lean source.

For each ranked lemma, Lean tries `exact`, introductions followed by `exact`,
and introductions followed by `apply` and local `assumption`. No candidate
is accepted merely because its metadata matches the goal. A successful invocation
must also report only standard Lean axiom dependencies (`propext`,
`Classical.choice`, `Quot.sound`), or no axioms; missing or unexpected audit output
is rejected. The selected lemma name records the attempted library dependency,
not a complete transitive proof-dependency graph. No `sorry` is generated.
The optional exported file is a Lean theorem, not a LOGOS proof certificate.
`UNKNOWN` (exit 3) means no accepted proof within limits, not falsehood.
Setup errors return exit 2. Output files use exclusive creation. Use new paths.

The prover uses at most top-k candidate Lean processes (plus an import preflight)
under a total timeout of 1–300 seconds. It is deliberately a single-lemma baseline,
not a general Mathlib tactic or multi-lemma search engine. It trusts the installed
Lean and Mathlib environment; it is not a sandbox for arbitrary Lean code.

## Tests

Python tests cover retrieval, ranker serialization, malformed names, closed-goal
translation and mocked subprocess results. With Mathlib installed, run
`LOGOS_TEST_MATHLIB=1 python -m pytest -q tests/test_mathlib.py`. That test extracts
real Nat declarations and checks addition commutativity, primality of two and
rejection of an invalid goal. Real Lean/Mathlib execution was not possible in the
packaging environment. The dedicated CI job must pass before merging.
