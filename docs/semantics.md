# Classical propositional semantics

A valuation is a mapping from each propositional atom to a Boolean value.
The evaluator uses classical two-valued truth functions: negation, conjunction,
disjunction, material implication and biconditional. All occurring atoms must
have Boolean assignments when calling `evaluate`; additional keys are ignored.

## CLI

```sh
logos evaluate 'P -> Q'
logos truth-table 'P -> Q'
logos entails 'Q' --premise 'P' --premise 'P -> Q'
logos entails 'P' --premise 'Q' --premise 'P -> Q'
```

`evaluate` counts every valuation and classifies a formula as tautological,
contradictory or contingent. Satisfiability means at least one true valuation;
validity means every valuation is true. `entails` checks whether any valuation
satisfies all premises while falsifying the conclusion, stopping at the first
countermodel. With no premises, entailment is equivalent to validity. An
inconsistent premise set entails every conclusion in classical logic.

Valid and invalid logical results both exit successfully (status 0); malformed
input and exceeded enumeration limits exit with status 2. A witness `{}` means
an empty valuation, which is distinct from `(none)` (no witness).

## Python API

```python
from logos.logic.semantics import analyze, entails, evaluate, truth_table
from logos.parser import parse

formula = parse('P -> Q')
assert not evaluate(formula, {'P': True, 'Q': False})
assert analyze(formula).countermodel == {'P': True, 'Q': False}
assert len(list(truth_table(formula))) == 4
assert entails((parse('P'), formula), parse('Q')).valid
```

## Complexity and limits

For n distinct atoms, there are 2**n valuations (one when n=0). Compilation
is iterative and the postfix program is reused across valuations. Evaluation
cost is linear in the number of syntax-tree nodes per valuation. Truth tables
are streamed; summaries keep only counts and first witnesses, rather than all
rows. Atom order is lexicographic, with False before True.

The default enumeration limit is 12 atoms; users may override it using
`--max-atoms` (0 to 20 inclusive). A formula exceeding the selected limit is
rejected, not classified as invalid. Larger formulas will require a more
scalable method (e.g. SAT solving). Entailment enumeration includes all atoms
appearing in premises or conclusion. Entailment's examined count may be less
than 2**n when an early countermodel is found.

Semantic validity is not a formal derivation. The later proof kernel will check
explicit inference steps independently of this engine.
