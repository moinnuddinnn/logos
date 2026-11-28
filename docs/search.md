# Automated symbolic theorem proving

LOGOS searches for explicit classical natural deduction derivations. It returns
only proofs accepted by the independent verification kernel for the exact goal
and ordered premises. The search procedure itself is heuristic, not a decision
procedure, and it is not formally verified.

## Usage

```sh
logos prove '(P & Q) -> (Q & P)'
logos prove 'R' --premise 'P | Q' --premise 'P -> R' --premise 'Q -> R'
logos prove 'P | !P' --certificate /tmp/logos-lem.json
logos verify /tmp/logos-lem.json --goal 'P | !P' --theorem
logos prove 'P -> Q'
logos prove 'P -> P' --max-depth 0
```

The last two commands intentionally exit nonzero.

| Status | Exit code | Meaning |
| --- | --- | --- |
| PROVED | 0 | A concrete proof was independently verified |
| COUNTERMODEL | 1 | A valuation satisfies every premise and falsifies the goal |
| UNKNOWN | 3 | Search did not produce a proof within its limits |
| Input or verification error | 2 | Malformed input or rejected certificate/operation |

An UNKNOWN result is not evidence of invalidity. A semantic precheck is used
when the number of atoms does not exceed the configured limit. It can produce a
countermodel, but a positive semantic result never substitutes for a proof.
If the atom limit is exceeded, the semantic check is skipped; search can still
find a proof. Certificates are written only for PROVED results; existing files
at the specified path are not deleted on an unsuccessful search.

## Search algorithm

1. Validate the inputs and configuration; optionally enumerate Boolean valuations.
2. Start from the premises and iteratively deepen the goal-directed search.
3. Saturate visible formulas with elimination rules: conjunction, biconditional,
   double negation, implication and explicit contradiction.
4. Decompose the goal using introduction rules, recursively solve antecedents
   of known implications, split on known disjunctions and try classical reductio.
5. Detect cycles by comparing the current goal and saturated visible formula set
   against ancestor states. Backtracking is on immutable proof plans, not on a
   shared mutable proof builder.
6. Replay a successful plan into a scoped natural deduction proof, caching emitted
   lines only within scopes where they remain visible. Reiterate when needed to
   close a subproof at the correct line.
7. Check the finished proof with the independent kernel and exact premises and
   conclusion. Only then report PROVED.

This is deterministic, bounded and not guaranteed to find every valid formula.
A later learned model will rank proof actions, but cannot bypass the kernel.

## Limits

| Option | Default | Allowed range |
| --- | --- | --- |
| --max-depth | 12 | 0–32 |
| --max-states | 50000 | 1–1000000 |
| --max-lines | 2000 | 1–10000 |
| --max-atoms | 12 | 0–16 |

The state counter measures work units (goal calls and forward/backward scans),
not unique nodes. The work budget is shared across iterative-deepening rounds;
semantic enumeration and proof replay have separate limits. Depth bounds recursive
search branching, not proof length or forward-chain length. The input is limited
to 128 premises, 4096 total formula nodes and formula depth 60. Proof length is
limited by the line budget and certificate format also has its own resource limits.
The limits are not wall-clock time guarantees. The algorithm may be exponential
and does not claim optimal or shortest derivations.

## Python API

```python
from logos.parser import parse
from logos.search import Status, prove
from logos.verification.kernel import verify

result = prove(parse('Q'), [parse('P'), parse('P -> Q')])
assert result.status is Status.PROVED
verify(result.proof, expected_goal=parse('Q'),
       expected_premises=(parse('P'), parse('P -> Q')))
```

The search API accepts ASTs and returns an immutable result record with status,
proof or countermodel, work count, depth, valuation count and reason.
