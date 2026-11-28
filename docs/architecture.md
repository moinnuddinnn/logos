# Architecture

Source text -> tokenizer -> parser -> immutable syntax tree.

The syntax tree now feeds the classical semantics engine: a postfix compiler,
Boolean stack evaluator, streamed valuation generator, formula classifier and
entailment checker. This engine provides exhaustive bounded semantic decisions
and countermodels, not derivations in a formal proof calculus.

The normal-form engine transforms ASTs using classical equivalences. The semantics
engine independently checks equivalence and can return distinguishing valuations.
See [normal forms](normal-forms.md).

Future path: syntax tree -> symbolic proof search -> independent proof checker.
A later neural model ranks candidate inference actions; it cannot certify proofs.
A future Lean adapter will offer external formal checking. No neural packages are
required for this block. See [semantics](semantics.md).
