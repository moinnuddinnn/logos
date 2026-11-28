# Natural deduction

Block 5 implements a classical propositional natural-deduction builder. It
constructs a derivation from explicit user-supplied actions, checking inference
rules and assumption visibility before adding a line. It does not yet search
for a derivation or independently verify arbitrary serialized proof objects.

## Rules

Line references and closed block references are ordered. A block is identified
by its opening assumption line number.

| Rule | Inputs | Result |
|---|---|---|
| `reit` | A | A |
| `and_intro` | A, B | A & B |
| `and_left` / `and_right` | A & B | A / B |
| `or_left` / `or_right` | A / B, explicit target A \| B | A \| B |
| `or_elim` | A \| B; blocks A...C and B...C | C |
| `imp_elim` | A -> B, A | B |
| `imp_intro` | closed block A...B | A -> B |
| `not_intro` | closed block A...false | !A |
| `not_elim` | A, !A | false |
| `false_elim` | false, explicit target C | C |
| `true_intro` | none | true |
| `dne` | !!A | A (classical) |
| `iff_intro` | A -> B, B -> A | A <-> B |
| `iff_left` / `iff_right` | A <-> B | A -> B / B -> A |

The double-negation elimination rule makes the calculus classical. Formula
matching is syntactic, not semantic: equivalent formulas are not silently
substituted. An explicit `conclusion` is required for disjunction introduction
and explosion and may optionally assert the result of other rules.

## Scope discipline

Every line has a one-based number and an immutable scope path, made of its
open assumption line IDs. A line may cite only earlier lines whose scope is a
prefix of the current scope. `close` seals the last line of the active subproof
as its conclusion, returns to the parent scope and makes internal lines
inaccessible. A closed subproof may be used by discharge rules in its immediate
parent scope, never in a sibling or ancestor outside that parent. Two distinct
closed subproofs are required for disjunction elimination. Completing a proof
requires a final root-level line matching the goal and no open assumptions.
Unused closed subproofs are permitted; they contribute no dependencies.

## JSON format

The root object has exactly `premises`, `goal`, and `steps`. Premises become
initial numbered lines. Steps are objects of the following forms:

- `{"assume": "P"}` opens a new subproof and creates a numbered line.
- `{"close": true}` closes it without creating a line.
- `{"rule": "imp_elim", "refs": [1, 2]}` applies a rule.
- `{"rule": "imp_intro", "blocks": [1]}` applies a discharge rule.
- `{"rule": "or_left", "refs": [1], "conclusion": "P | Q"}` supplies a target.

For example, `examples/proofs/identity.json` constructs P -> P from no premises.

```sh
logos rules
logos deduce examples/proofs/identity.json --ascii
logos deduce examples/proofs/cases.json
```

Python API:

```python
from logos.parser.parser import parse
from logos.proof import Deduction

builder = Deduction()
line = builder.assume(parse("P"))
builder.close()
builder.derive("imp_intro", blocks=[line.number])
proof = builder.finish(parse("P -> P"))
```

Invalid operations raise `ProofError`; the CLI exits with status 2 on invalid
scripts. The independent semantics engine is used in tests as an additional
soundness oracle for small examples, not as a substitute for rule checking.
The next milestone introduces independent certificate verification before
symbolic search and neural rule selection.
