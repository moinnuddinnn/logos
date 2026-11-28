# Arithmetic theories and proof-producing computation

Block 17 uses the first-order language with `zero`, `succ/1`, `add/2`, and
`mul/2`. Numerals are successor terms; for instance, `succ(succ(zero))` is two.
The public arithmetic commands require closed formulas in this signature.

## Theory boundary

`pa` admits six nonlogical axioms (successor nonzero, successor injectivity,
addition zero/successor, multiplication zero/successor), plus the first-order
induction schema. `recursive` admits just the four recursion equations. These
are fixed profiles, not a general user-defined theory language. Equality and
logical rules remain in the unchanged first-order kernel.

For a formula P(x) with possible parameters, the induction instance is
`(P(zero) & forall x. (P(x) -> P(succ(x)))) -> forall x. P(x)`.
Any other free parameters are universally closed. The arithmetic certificate
checker reconstructs and compares each proposed schema instance up to
alpha-equivalence. It checks that every premise belongs to the selected theory,
then relies on the independent first-order proof checker. A valid sequent with
an arbitrary assumption is not necessarily a theorem of PA. In particular,
`fol-verify` alone is insufficient for arithmetic-theory certification.

## Proof construction

- Match oriented universal equations against a term and instantiate them using
  universal elimination. Rewriting inside function arguments is justified by
  equality substitution applied to reflexivity. Combine rewrites by equality
  transitivity; compare normal forms via symmetry and transitivity.
- Introduce universally quantified variables using fresh eigenconstants.
- For a universally quantified equality, try induction if direct rewriting
  fails. Prove the base case and the successor step under the induction
  hypothesis; discharge that hypothesis with implication introduction and
  generalize with universal introduction. Apply a legitimate induction axiom
  via conjunction introduction and modus ponens. Generalize outer eigenconstants
  in the axiom schema before using it, so they never enter the global premises.
- If direct search fails, derive zero-addition and left-successor addition as
  lemmas, then retry with their proofs as rewrite rules. They are not additional
  trusted axioms.

`--max-work` limits search operations (1 to 200000); there are also rewrite,
term-size and existing kernel/certificate limits. Proofs are tree-shaped, so
reusing lemmas may duplicate proof nodes. The prover is incomplete: `UNKNOWN`
means a supported derivation was not found. It is not a countermodel. Search is
focused on closed equations and universally quantified equations, plus exact
axiom recognition. It does not generally search arbitrary PA formulas or
induction hypotheses other than equations. There is no neural arithmetic policy.

## Examples

```sh
logos pa-axioms
logos pa-normalize 'mul(succ(succ(zero)),succ(succ(zero)))'
logos pa-prove 'forall x. add(zero,x)=x' --show-proof
logos pa-prove 'forall x. forall y. add(x,y)=add(y,x)' --certificate /tmp/pa-comm.json
logos pa-verify /tmp/pa-comm.json --goal 'forall a. forall b. add(a,b)=add(b,a)'
logos pa-prove 'forall x. add(x,zero)=x' --theory recursive
```

A `pa-verify` result is derivability relative to the selected axioms, not a
formal metatheorem establishing the consistency of PA. Certificates reuse the
first-order JSON format and contain explicit premises; verification must specify
the intended theory (default `pa`) and preferably the expected goal. No Python
arithmetic evaluator is trusted to establish a theorem.
