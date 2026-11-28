# Lean 4 bridge

Block 18 pins Lean 4.19.0 (an explicit reproducibility choice, not a claim that this
is the newest release). There is no Mathlib dependency. The Python-only package
still works without Lean. Install elan using the official Lean installation guide:
https://lean-lang.org/install/manual/ . From the repository root, run
`elan toolchain install leanprover/lean4:v4.19.0`, `lean --version`, and `lake build`.

## Workflow

```sh
mkdir -p runs/lean
logos prove 'P | !P' --certificate runs/lean/lem.json
logos lean-export runs/lean/lem.json --kind prop --output runs/lean/LEM.lean
logos lean-verify runs/lean/lem.json --kind prop
lean runs/lean/LEM.lean
logos fol-prove 'forall x. exists y. x=y' --certificate runs/lean/fol.json
logos lean-verify runs/lean/fol.json --kind fol
logos pa-prove 'forall x. forall y. add(x,y)=add(y,x)' --certificate runs/lean/pa.json
logos lean-export runs/lean/pa.json --kind pa --output runs/lean/PA.lean
logos lean-verify runs/lean/pa.json --kind pa
```

Use fresh output paths. `lean-export` performs local certificate verification and
translation only. `lean-verify` translates the certificate again, runs the selected
Lean executable in a temporary directory and reports success only on exit code 0.
`--lean` selects a trusted executable and `--timeout` bounds subprocess duration
(1–300 seconds, default 60). The bridge does not execute arbitrary source files
through its certificate CLI. The generated file is standalone and contains one
`logos_export` theorem. Source exports use exclusive file creation. Errors return
code 2. The project root selects the pinned toolchain when using elan.

## Translation contract

* Propositional line proofs become `have` statements; discharged assumptions become
  local implication proofs. References and subproofs retain the original scope.
* First-order proof trees become explicitly typed Lean terms. Predicates and functions
  in the sequent are represented by parameters over a nonempty domain `D : Type`.
  Free variables are individual parameters. Numeric identifiers avoid collision with
  Lean keywords. Symbols occurring only in a proof receive arbitrary interpretations
  (False for propositions and predicates, a chosen domain element for terms).
* Universal introduction abstracts a fresh eigenparameter; existential elimination
  passes a locally scoped witness to `Exists.elim`. Equality substitution uses
  `congrArg` on the certificate's predicate template followed by `Eq.mp`.
* Arithmetic goals are interpreted over Lean's `Nat`, with `zero`, `succ`, `add`, `mul`
  mapped to their standard operations. Theory membership is checked before export.
  The six base axioms are discharged by core Nat lemmas; accepted induction instances
  are derived using `Nat.rec` with an explicit motive. The final proof follows the
  input derivation, rather than invoking a library theorem for its conclusion.
  `recursive` is supported as an input theory restriction; the exported theorem is
  still interpreted over `Nat`, not over every model of those four recursion axioms.

Generated code uses explicit proof terms and does not introduce `sorry`, `admit`,
new axioms, or proof-search tactics. Warnings are treated as errors. Classical
reasoning and choice are allowed. The proof uses trusted Lean core declarations.

## Limits and testing

This is cross-checking of translated individual derivations, not a formal proof of
the Python kernel's soundness, not a verified compiler and not a general Lean
frontend. The translator itself is part of the trust boundary for matching source
and target meanings. Lean may reject a translation or hit its own resource limits.
The original first-order certificate format does not encode the arithmetic profile;
choose `--kind pa` or `--kind recursive` explicitly for theory-relative checks.

Python tests exercise all three translations, scoped proofs, adversarial theory
premises and subprocess errors. Real Lean integration tests run when `lean` is on
PATH; they skip otherwise. CI installs the pinned toolchain and requires actual
Lean execution. During development here, the Lean executable was unavailable and
network installation was blocked, so external kernel acceptance remains unverified
until that job or a local Lean run passes.
