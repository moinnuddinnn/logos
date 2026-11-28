# Verified synthetic theorem datasets (Block 8)

The generator constructs propositional problems from 19 sound theorem/argument
families and one unconstrained random-formula family. Each problem is a goal and
an ordered list of premises. Random formula substitutions vary syntactic shape,
atom names, constants and connectives. The bounded symbolic prover attempts a
natural deduction proof; countermodels and inconclusive searches are counted and
excluded. Certificates are independently checked against the original problem.
This is synthetic proof data, not a dataset of human mathematical reasoning.

## Generate and audit

```sh
logos dataset-generate --count 1000 --seed 42 --output datasets/generated/v1
logos dataset-check datasets/generated/v1
```

The output directory must not already exist. The generator returns exactly the
requested number of distinct, verified problems with at least one inference
example, or fails without publishing a dataset. It uses Python's seeded Random
and is deterministic for a fixed implementation/environment and configuration.
The default attempt budget is 30 times the requested count. Use `--formula-depth`,
`--atom-count`, `--max-states` and `--max-attempts` to adjust diversity and cost.
Limits: 5000 problems, formula substitution depth 0–4, 1–10 atom names,
100000 search work units per candidate, 256 proof lines, 150000 attempts.
Small configurations may exhaust their distinct candidate space.

## Storage format

Each split (`train.jsonl`, `validation.jsonl`, `test.jsonl`) stores one JSON
object per problem. `manifest.json` records configuration, generation outcome
counts, per-split label distributions and SHA-256 hashes of canonical JSON lists.
Records contain `schema`, `id`, `group`, `split`, `family`, `difficulty`,
`search`, `certificate` and `examples`.

The certificate contains the actual goal, premises and all deduction lines.
Difficulty is a descriptive proxy based on proof line count (easy <=4,
medium <=10, hard >10), not a theorem complexity measure. Search work is the
prover's operation counter, not runtime. Metadata is not a training feature.

Each example predicts the rule used to derive a known local conclusion:

- `goal`: ASCII formula of the local conclusion, not necessarily the global goal.
- `context`: earlier lines visible in the current scope, with formula and line ID.
- `closed_blocks`: prior immediate-child subproof summaries with their assumption,
  conclusion, hypothesis and result. Closed siblings are not visible as lines.
- `scope`: active assumption IDs.
- `label`: one of the 17 natural deduction inference rule identifiers.
- `refs`, `blocks`: supervised reference IDs, not input features.
- `line`: target proof line ID; use for bookkeeping, not as a predictive feature.

Premise and assumption lines are not inference labels. The examples are
teacher-forced local deductions, not full search-state trajectories or a record
of failed search branches. For a future search policy, instrument the search
engine directly and evaluate against an unguided baseline. Do not feed the
certificate, family, difficulty, split, ID, label, refs, blocks or later proof
lines into a rule classifier. Some rules may be rare or absent.

## Splitting and audit

Exact problem IDs hash the ordered premises followed by the goal. A structural
group key additionally renames atoms by order of first occurrence. All proofs
and examples of a group are assigned together using a deterministic hash bucket:
80% train, 10% validation, 10% test in expectation, not guaranteed exact sizes.
Small datasets may have empty partitions. This prevents exact and alpha-renamed
problem overlap, but not semantic equivalence, template overlap, reordered
premises, or shared subexpressions. A stronger out-of-distribution benchmark can
hold out entire theorem families. The dataset is not a balanced benchmark.

`dataset-check` re-verifies certificates with the independent kernel, reconstructs
all inference examples, checks IDs, group assignments, duplicate IDs, statistics
and split hashes. It does not reproduce search metadata or prove the origin of
the data. Hashes are integrity checks, not signatures. Input is read with row
and record-count limits; the generator and auditor keep data in memory, so large
or unusually complex datasets can use substantial RAM.
