# Architecture

Source text -> tokenizer -> parser -> syntax tree -> symbolic proof search -> independent proof checker.

A later neural model ranks candidate inference actions. It cannot certify proofs. A future Lean adapter will offer independent formal checking. The current implementation produces tokens and immutable syntax trees; parsing checks syntax, not truth or provability. Offsets are zero-based Python string indices. No neural packages are required for this block.
