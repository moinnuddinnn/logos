# Neural-guided proof search

The existing NumPy MLP provides a prior over rule labels. A search state contains the
current goal, saturated visible context, assumption depth and remaining search depth.
A candidate action identifies a rule, source formula (if needed), subgoals and assumptions.
The current scorer uses only the goal, visible context and assumption depth. It uses the
rule probability as the action score, so multiple actions with the same rule tie. It does
not use the remaining depth, source or subgoal details. No retraining is required.

The original local-rule classifier was not trained on backward search decisions. This is
transfer of a heuristic, not a learned action-specific policy or a probability of proof
success. The symbolic immediate applicability filter is deliberately not used: most
backward actions require subgoals that have not been proved yet.

Both modes enumerate the same candidates, use stable ordering for equal scores and
apply identical proof construction and verification. Forward saturation remains
symbolic. The scorer is called only when competing actions exist. If the encoder cannot
represent a search state, all scores are equal and original ordering is used. A malformed
checkpoint is an error, not a silent fallback. The bounded search can still return UNKNOWN.

## Traces

`logos prove FORMULA --trace NEW_PATH [--model CHECKPOINT] [--trace-limit 2000]`
exports a JSON document with schema `logos-search-trace-v1`. Each decision records
its goal, context, scope depth, remaining depth, candidate actions, traversal order,
optional scores and outcomes. Outcomes are:

- `success`: this candidate returned a local proof plan at the current depth;
- `failed`: this attempt returned no plan at its current depth;
- `interrupted`: a resource limit interrupted the attempt;
- `untried`: the search did not reach this candidate.

A local success need not belong to the final accepted proof. Failed is not a logical
invalidity label, and untried is not a negative label. Decisions may repeat due to iterative
deepening. Trace length is capped; `dropped` counts omitted decisions. This diagnostic
format is not an independently checked proof certificate. Trace output paths must be new.

## Matched-budget benchmark

`logos search-benchmark DATASET --model CHECKPOINT --split test --count 500 --max-states 10000`
checks the original dataset before comparing both modes on identical selected problems.
The count is an upper bound; problems are taken in stored order. The comparison alternates
execution order and reports solve rate, total work, time, proof lengths and paired outcomes.
The work counter includes symbolic saturation, candidate enumeration and action attempts;
it excludes neural inference operations. Both modes share the new accounting, which is not
numerically comparable to Block 11 work counters. Elapsed time includes proof checking and
neural inference but excludes checkpoint loading and dataset audit. Timing is hardware
specific and single-run; use repeated independent benchmarks for stronger conclusions.

On the existing 119-problem held-out partition with the Block 10 checkpoint and 10,000 work
units per problem, both modes solved 119. Symbolic work was 3,527, guided work 3,491;
6 problems used less work guided, 3 used more and 110 tied. The measured total times were
approximately 19 ms and 42 ms respectively. No wall-clock speedup was observed. The dataset
consists of relatively easy synthetic problem families and is not a test of general theorem
proving ability. An action-specific policy trained on search trajectories and harder
out-of-distribution tests are still future work.
