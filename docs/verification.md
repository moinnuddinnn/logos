# Independent proof verification (Block 6)

The kernel checks explicit classical propositional natural deduction proofs. It
shares immutable AST and proof record types with the builder, but implements its
own rule validation and scope reconstruction. It calls neither the builder's
inference routine nor the semantic evaluator. It is tested software, not a
formally verified implementation or a Lean kernel.

## Trusted statement

A proof establishes a goal relative to its declared premises. A valid certificate
can still prove the wrong statement for your application. Pin the expected goal
and premise list from outside the certificate:

```sh
logos deduce examples/proofs/identity.json --certificate /tmp/identity.json
logos verify /tmp/identity.json --goal 'P -> P' --theorem
logos verify examples/certificates/cases.json --goal R --premise 'P | Q' --premise 'P -> R' --premise 'Q -> R'
```

`--theorem` requires zero premises. `--premise` is repeatable and checks the
ordered premise list exactly. Omitting these flags checks the certificate's own
statement, displayed in the output. A rejection returns exit code 2.

## Kernel invariant

Each accepted line has a one-based sequential ID, valid AST, exact rule arity,
and references only earlier visible lines or closed blocks in its current parent
scope. Premises occupy the initial lines and match the declared list. An assumption
opens a fresh scope identified by its line ID. Closing a scope reconstructs its
last local line; a closed scope cannot be reentered. Block metadata is compared
with the reconstructed boundaries, rather than trusted as evidence. The final
line is at the root and matches the stated goal.

Each line has a dependency set of premise and assumption IDs. Ordinary rules
union the dependencies of their referenced lines; discharge removes the relevant
assumption ID from each cited block's conclusion dependencies. The final set
must contain only declared premise IDs. This is dependency tracking, not a claim
that the resulting premise set is globally minimal.

## Certificate schema

`logos-proof-v1` JSON contains exactly `schema`, `premises`, `goal`, `lines` and
`subproofs`. Each line records `number`, `formula`, `rule`, `scope`, `refs` and
`blocks`. A subproof records the IDs `assumption` and `conclusion`. Formulas are
serialized using fully parenthesized ASCII operators. Duplicate JSON fields,
unknown fields, invalid IDs, wrong schema versions and invalid proof steps fail.
File input is bounded to 4 MB; proofs are bounded to 10,000 lines and formulas to
10,000 AST nodes, depth 128 and 40,000 characters of serialized text. These are
resource guardrails, not a denial-of-service guarantee.

The SHA-256 fingerprint covers the normalized serialized proof. It detects
content differences when compared to a separately trusted fingerprint. It is not
an embedded signature, authentication, or a substitute for logical checking.

## Python API

```python
from logos.parser.parser import parse
from logos.proof.script import load_script
from logos.verification import verify
from logos.verification.certificate import load_certificate, save_certificate

proof = load_script('examples/proofs/identity.json')
save_certificate(proof, '/tmp/identity.json')
result = verify(load_certificate('/tmp/identity.json'),
                expected_goal=parse('P -> P'), expected_premises=())
assert result.checked_lines == 2
assert not result.premise_lines
```

The next milestone is automated symbolic search. Its proposed certificates must
pass this kernel, regardless of the search algorithm or future neural guidance.
