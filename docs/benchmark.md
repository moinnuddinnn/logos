# Block 20 — Scientific benchmarking and inference caching

## Protocol

Generate a new suite independently of the proof-search backends. The generator
uses five families (chain, nested_cases, composition, classical and invalid),
round-robin, with distinct structural groups. Truth-table entailment supplies the
reference validity label, and the loader recomputes every label and group. No
problem is discarded because a particular prover fails to solve it. Invalid
arguments are negative controls. `--exclude-dataset` audits the provided original
dataset and excludes all its structural groups (all three partitions).

Structural groups are invariant under consistent atom renaming but are sensitive
to premise order. This is a compositional stress suite, not proof of strict
out-of-distribution independence or absence of every semantic/template overlap.
The checkpoint's training provenance is not verified automatically; supply the
actual source dataset for both models (if different, the exclusion guarantee is
only for the supplied dataset).

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
logos benchmark-generate --count 50 --seed 2026 --exclude-dataset datasets/generated/v1 --output runs/benchmarks/fresh.json
logos benchmark-run runs/benchmarks/fresh.json --ann-model runs/ann-v1/model.npz --rl-model runs/rl-v1/model.npz --seeds 42 43 44 --simulations 64 --max-states 2000 --output runs/benchmarks/fresh-report.json
```

Use new output paths for repeated runs. Both checkpoints are optional. With both,
11 modes are evaluated: symbolic DFS, UCT, uniform PUCT, ANN-guided DFS and PUCT,
RL-guided DFS and PUCT, and cached variants of the four learned modes. All modes
receive the same symbolic work, depth, proof line and semantic atom limits. MCTS
also receives the same simulation limit. Symbolic work is an engine counter, not
wall time, and excludes neural inference and semantic enumeration. The default
semantic precheck is shared by every mode. `--max-atoms 0` disables it on tasks
with atoms; invalid arguments may then return UNKNOWN, not COUNTERMODEL.

## Cache ablation

The cache key is the full immutable `SearchState` and ordered tuple of `Action`s,
including depth, context and source formulas. A fresh bounded LRU cache is
created for each problem/mode/seed; it is never shared across changing weights.
Only deterministic score functions are supported. Capacity zero disables
retention. The report checks exact status, work, proof fingerprint and
countermodel equality between paired cached and uncached runs. No search action
is removed and no proof verification is bypassed. Cache hashing has its own cost.

## Measurements and interpretation

Reports include per-task outcomes, family rates, mean and sample standard deviation
of valid-trial success across search seeds, total work and elapsed time, mean
verified proof length, cache hits/misses, and paired work comparisons on tasks
both modes solved. An additional independent verification of returned proofs or
countermodels is outside the timed region; the prover's own verification is inside.
Run order rotates between modes to reduce systematic order effects. Checkpoint
loading, suite construction and report serialization are outside the timing.
The report includes SHA-256 hashes of the suite and provided models. It does not
contain the models themselves. Repeated seeds on deterministic DFS duplicate
results; they are not independent problems or training runs. Do not interpret
seed variation as a population confidence interval.

Use `--memory` in a separate run to measure peak traced Python allocations. This
adds overhead and does not measure total process RSS or all native NumPy/BLAS
allocations. Do not compare profiled times with ordinary timing runs.

## Development experiment

Python 3.13.5, NumPy 2.3.5, single BLAS thread. Reproduced the original 1,000-problem
seed-42 dataset, trained the default ANN for 30 epochs and default RL model for
500 episodes. Suite seed 2026, 50 tasks, 905 excluded structural groups, three
search seeds (42,43,44), 2,000 work units and 64 simulations. There were 40 valid
and 10 invalid unique tasks, i.e. 120 valid and 30 invalid trials. All 11 modes
returned checked countermodels on all 30 invalid trials.

| Mode | Proved / 120 | Work | Seconds |
|---|---:|---:|---:|
| symbolic | 99 | 67950 | 0.113 |
| UCT | 112 | 72835 | 0.152 |
| uniform PUCT | 112 | 72835 | 0.223 |
| ANN DFS | 99 | 65010 | 0.377 |
| ANN DFS cached | 99 | 65010 | 0.375 |
| ANN PUCT | 114 | 62015 | 0.488 |
| ANN PUCT cached | 114 | 62015 | 0.457 |
| RL DFS | 108 | 65568 | 0.909 |
| RL DFS cached | 108 | 65568 | 0.863 |
| RL PUCT | 118 | 40759 | 0.989 |
| RL PUCT cached | 118 | 40759 | 0.883 |

These are measurements of one experiment, not a guarantee of speedup or accuracy.
RL PUCT improved the bounded solve count and work relative to symbolic DFS,
particularly on nested case splits, but remained slower in elapsed time. Timing
improvements with caching are modest and require repeated runs for reliable
measurement. The suite is now a development benchmark; use a fresh, independently
held-out benchmark before reporting final research claims. Other mathematical
backends (FOL, PA, Lean, Mathlib) are not compared by this propositional benchmark.
