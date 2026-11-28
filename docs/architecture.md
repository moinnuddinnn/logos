# Architecture

Source text -> tokenizer -> (future) parser -> syntax tree -> symbolic proof search -> independent proof checker.

A later neural model ranks candidate inference actions. It cannot certify proofs. A future Lean adapter will offer independent formal checking. The current implementation only produces tokens; even well-tokenized input can be syntactically invalid. Offsets are zero-based Python string indices. No neural packages are required for this block.
