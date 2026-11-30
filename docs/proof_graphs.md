# LOGOS Mathematical Proof Graphs

## Overview

LOGOS Studio supports interactive dependency graphs derived
from independently verified mathematical proof certificates.

Graphs provide an alternative presentation to Fitch natural
deduction and Gentzen-style inference trees.

## Architecture

```text
Verified certificate
         |
 Graph transformation
         |
 Directed dependencies
         |
 Topological layout
         |
     React Flow
```

## Propositional Logic

Every numbered proof line becomes a distinct graph node.

Ordinary references become directed inference edges.

Closed subproof citations become edges originating from
the subproof conclusion, carrying the complete discharged
assumption-conclusion range.

A subproof edge represents a citation of the entire closed
derivation, not unrestricted access to its conclusion.

The graph does not replace the original Fitch scope information.

## First-Order Logic and Arithmetic

Each proof-tree occurrence becomes a distinct graph node.

Child-to-parent edges retain premise ordering.

Repeated formulas remain distinct occurrences.

Quantifier instantiation terms and equality substitution
metadata are preserved in the node inspector.

## Automatic Layout

A topological traversal assigns dependency ranks.

Every directed inference edge proceeds from a lower rank
to a higher rank.

Nodes at the same rank are positioned horizontally.

This is a deterministic layered layout, not an optimized
minimum-crossing graph drawing algorithm.

## Interactive Features

- Zooming and panning.
- Minimap navigation.
- Node inspection.
- Incoming and outgoing dependency navigation.
- Transitive dependency highlighting.
- Mathematical inference notation.
- Complete graph JSON export.

Dependency highlighting follows recorded graph edges.
It does not necessarily include every line of a cited
closed subproof.

## Resource Limits

The interactive canvas is limited to 250 nodes.

Larger graphs remain available for JSON export.

The original certificate and existing derivation views
remain available regardless of canvas size.

## Verification Boundary

Graph rendering performs no mathematical inference.

Graphs are read-only and cannot introduce new proof edges.

The exported graph is a presentation artifact, not an
independently verifiable proof certificate.

The existing verification kernels remain authoritative.

## Testing

```sh
cd studio
npm run test:graph
npm run build
npm run test:e2e
```

The standalone graph model is tested using Node's
built-in test runner.
