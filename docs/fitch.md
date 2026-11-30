# LOGOS Fitch Natural Deduction

## Overview

LOGOS Studio presents independently verified propositional
natural deduction certificates using Fitch-style notation.

The presentation layer does not perform mathematical inference
or modify the original proof certificate.

## Architecture

```text
Symbolic or neural-guided proof search
                  |
        Independent kernel
                  |
         Verified certificate
                  |
        Fitch presentation model
                  |
      Interactive React visualization
```

## Scope Representation

Every proof line contains a scope path consisting of open
assumption line IDs.

Closed subproofs explicitly record their assumption and
conclusion line numbers.

The Fitch renderer derives opening and closing boundaries
from these certificate fields.

Nested subproofs and single-line assumption blocks are supported.

## Inference Notation

| Internal rule | Display notation |
|---|---|
| and_intro | ∧I |
| and_left | ∧E₁ |
| and_right | ∧E₂ |
| or_left | ∨I₁ |
| or_right | ∨I₂ |
| or_elim | ∨E |
| imp_intro | →I |
| imp_elim | →E |
| not_intro | ¬I |
| not_elim | ¬E |
| false_elim | ⊥E |
| true_intro | ⊤I |
| dne | DNE |
| iff_intro | ↔I |

## Interactive Dependencies

Click a line number to select a proof line.

Click a reference to highlight the referenced line.

Click a closed subproof citation to highlight its complete range.

Click an inference rule to display its mathematical explanation.

## Export

The Fitch text export provides a readable representation of
the derivation, including assumption boundaries and citations.

It is a presentation artifact, not a machine-verifiable certificate.

The original JSON certificate remains independently verifiable
using the existing LOGOS verification commands.

## Verification Boundary

All proof acceptance decisions remain the responsibility
of the existing independent mathematical kernel.

The Fitch presentation model is not a second verification kernel.

First-order and arithmetic proof trees retain their existing
presentation until the subsequent proof-tree visualization milestone.

## Tests

```sh
cd studio
npm run test:fitch
npm run build
npm run test:e2e
```
