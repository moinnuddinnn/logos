# Quantified natural deduction and unification

Block 16 adds a separate classical first-order calculus with equality. The old
propositional engine and ANN/RL checkpoints are unchanged. Domains are assumed
nonempty; functions are total. Free variables are interpreted parametrically.

## Robinson unification

`logos fol-unify 'f(?x,a)' 'f(b,?y)'` computes a solved substitution mapping
`?x` to `b` and `?y` to `a`. Variables use `?`, while bare names denote constants.
The algorithm decomposes matching function applications, substitutes bindings
into pending equations and existing bindings, and rejects symbol/arity clashes
and cyclic bindings (occurs check). It returns an idempotent MGU, not a proof.

## Proof rules

Each proof node contains a formula, rule, children, and rule-specific metadata.
The kernel recursively checks all children under their lexical contexts. `hyp`
can reference only an available premise or assumption. The other propositional
rules are conjunction, disjunction, implication, negation, truth, explosion,
biconditional rules and classical double-negation elimination.

- `forall_elim`: from a universal formula, instantiate its binder with a term.
- `forall_intro`: derive an instance with a fresh constant parameter not present
  in the surrounding context or conclusion.
- `exists_intro`: verify an actual instance for a specified witness term.
- `exists_elim`: prove the goal under an instance with a fresh parameter, absent
  from the context, existential premise and goal. Discharge that assumption.
- `eq_refl`, `eq_sym`, `eq_trans`: usual equality rules.
- `eq_subst`: from `s=t` and `A[s/x]`, infer `A[t/x]`, where the certificate
  supplies the formula template `A` and variable `x`. Substitution is
  capture-avoiding.

The kernel checks cross-formula function/predicate arities and alpha-equivalence.
Freshness checks use function-symbol occurrences (separate from variable names).
This is an independently implemented executable checker, not a machine-proved
soundness theorem.

## Search

`fol-prove` uses iterative deepening and forward saturation over finite term
pools, then backward introduction rules, case analysis and classical reductio.
Direct atomic instances can infer a term by unification and confirm that its
capture-avoiding instantiation exactly matches the intended formula. It supports
some equality reasoning, not a general equality saturation or resolution engine.
Search is bounded and incomplete: `UNKNOWN` is not a countermodel. The search
work budget counts selected operations, not a strict wall-clock or memory bound.
Default depth is 8 (maximum 16); default work is 20000 (maximum 200000).

```sh
logos fol-prove 'exists x. Q(x)' --premise 'exists x. P(x)' \
  --premise 'forall x. P(x) -> Q(x)'
logos fol-prove 'P(f(b))' --premise 'a=b' --premise 'P(f(a))'
```

The proof tree is displayed root-first; child indentation means premises of the
parent inference. Each node is checked independently of the search algorithm.

## Certificates

`logos-fol-proof-v1` JSON stores the goal, premises and recursive proof nodes.
The loader rejects duplicate fields, malformed schemas and proof nodes with
invalid rule arity, unexpected metadata or unsound inference. The checker
limits proof depth to 128 and nodes to 10000. Files are limited to 4 MB.
Certificate creation uses exclusive file creation to avoid overwriting.
Always bind the expected theorem and premises for externally supplied proofs:

```sh
logos fol-prove 'forall x. x=x' --certificate /tmp/fol-reflexivity.json
logos fol-verify /tmp/fol-reflexivity.json --goal 'forall y. y=y' --theorem
```

Without `--goal` and `--theorem`/`--premise`, verification checks the sequent
claimed by the certificate, not that it matches some external requested sequent.

## Limitations

There is no finite-model counterexample finder, general first-order resolution,
skolemization or complete proof search. Neural models still use propositional
features. First-order syntax does not yet assign meaning to arithmetic symbols;
Peano axioms and induction are planned for Block 17. First-order validity is
undecidable, so bounded search can legitimately return UNKNOWN even for a valid
formula.
