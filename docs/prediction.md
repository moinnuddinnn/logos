# Block 11: Local inference rule prediction

The NumPy checkpoint is loaded once by `RulePredictor`. Its `probabilities(states)`
method encodes a batch of `State` objects using the existing 304-dimensional feature
schema, applies the checkpoint's training-only normalization, and returns the raw
17-class softmax distribution. `predict(state, top_k=5, applicable_only=False)`
returns ranked immutable `Prediction` records; ties use the existing label order.

```sh
logos predict-rule Q --premise 'P -> Q' --premise P \
  --model runs/ann-v1/model.npz --top-k 5
logos predict-rule 'P -> P' --block P P \
  --model runs/ann-v1/model.npz --applicable-only
logos ann-report datasets/generated/v1 --model runs/ann-v1/model.npz --split test
```

`--premise` supplies visible context formulas, not necessarily external premises;
`--block H R` supplies a *previously justified* closed subproof from H to R in the
current parent scope. `--scope-depth` is a feature only. The prediction command
trusts these inputs and does not establish the existence or validity of any subproof.
The independent verification kernel remains the only acceptance gate for proofs.

## Immediate applicability

`applicable_rules(state)` is dependency-free and checks whether existing context
formulas and accessible closed subproofs can directly yield the local goal using any
of the 17 natural deduction rules. For proof by cases with identical disjuncts, two
distinct blocks are required, even if their formula pairs are identical.
The filter does not open new assumptions, construct new subproofs, choose references,
or recursively search. An empty candidate set does not imply that the goal is false
or unprovable. The unfiltered ranking can still suggest rules for investigation.

Filtering retains the original model probabilities, without renormalizing them.
They are neither calibrated confidence estimates nor probabilities of theorem validity.

## Evaluation

`ann-report` audits the original certificate dataset, then reconstructs each local
state in the requested split. It reports raw and filtered top-1/top-3 agreement with
teacher labels, rule-level precision/recall/F1, a confusion matrix, expected calibration
error (10 equal-width bins), the training majority baseline, label availability,
the first applicable rule baseline (fixed label order), and candidate ambiguity.
Rules with zero precision/recall denominators are reported as zero. Timing covers
encoding and batched neural inference, and separately filtering and ranking, excluding
dataset auditing and checkpoint loading. Times are machine-dependent.

### Reference experiment

Block 10's default 30-epoch checkpoint and the original 1,000-problem seed-42 dataset
were evaluated without retraining on its 254 held-out local examples. Raw top-1 was
91.73%, raw top-3 99.21%, filtered top-1 and top-3 100%, and the fixed-order symbolic
baseline 100%. Every example had exactly one applicable rule. Raw top-1 calibration
error was 0.0281. These are local teacher-label metrics, not theorem-solving results.

The perfect symbolic baseline makes this dataset unsuitable for demonstrating a
neural advantage in rule selection after filtering. Block 12 needs search-state
traces including unfinished subgoals, competing actions, unsuccessful branches and
matched-budget comparisons to an unguided symbolic search. No neural guidance is
connected to `logos prove` in Block 11.
