# Classical logical equivalence and normal forms

`equivalent` checks all valuations over the union of the two atom sets, stopping
at the first disagreement. The returned countermodel (which can be empty for
constant formulas) gives a valuation under which the formulas differ.

```sh
logos equivalent 'P -> Q' '!P | Q'
logos equivalent 'P -> Q' 'Q -> P'
logos eliminate 'P <-> Q'
logos normalize '!(P -> Q)' --form nnf
logos normalize 'P | (Q & R)' --form cnf
logos normalize 'P & (Q | R)' --form dnf
logos simplify '(P & true) | (Q & false)'
```

## Transformation stages

1. Replace `A -> B` with `!A | B`, and `A <-> B` with
   `(!A | B) & (!B | A)`.
2. Push negation inward with double negation and De Morgan's laws, evaluating
   negated constants. NNF has negation only directly over atoms.
3. For CNF, distribute disjunction over conjunction, obtaining a conjunction
   of disjunctions of literals. For DNF, distribute conjunction over
   disjunction, obtaining a disjunction of conjunctions of literals.
   Single literals and Boolean constants are accepted as degenerate forms.

These transformations are equivalent, not merely equisatisfiable. No fresh
variables are introduced. Results are not necessarily minimal or canonical.
`simplify` independently performs constant folding, double negation,
idempotence, complementary pairs and elementary implication/biconditional
identities. It is not a general Boolean minimizer.

## Resource limits

Equivalence uses the existing semantics limit (12 atoms by default, at most
20). Normalization can expand exponentially, even with few distinct atoms.
`--max-nodes` bounds both the number of syntax-node occurrences in inputs and
outputs and the cumulative recursive transformation steps (default 10,000;
maximum 100,000). This conservative budget can reject formulas whose final
output would fit. Excessive nesting is reported as a transformation error.
A failed transformation returns no partial normal form. These are safeguards,
not a runtime guarantee. A future SAT solver may use a Tseitin encoding instead
of full equivalent CNF expansion; such an encoding introduces auxiliary atoms.

## Python API

```python
from logos.logic.normal_forms import equivalent, is_normal_form, normalize
from logos.parser import parse

formula = parse('P | (Q & R)')
cnf = normalize(formula, 'cnf')
assert is_normal_form(cnf, 'cnf')
assert equivalent(formula, cnf).equivalent
```

The normal-form engine works independently of neural dependencies.
