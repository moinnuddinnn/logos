# LOGOS Graphical Doctor

## Overview

LOGOS Studio exposes the existing mathematical environment
diagnostics through a shared graphical panel.

The panel is accessible through the toolbar and command
palette.

## Diagnostic Profiles

Mathematical kernels:

- Python runtime.
- Propositional kernel.
- First-order kernel.
- Peano arithmetic kernel.
- Recursive arithmetic kernel.

Complete environment:

- All core mathematical diagnostics.
- NumPy.
- Temporary SQLite and Alembic checks.
- PostgreSQL configuration detection.
- Node.js and Studio dependencies.
- Neural checkpoint detection.
- Lean and Lake detection.
- Mathlib index detection.
- Compiled frontend detection in standard locations.

## Status Interpretation

PASS indicates a successful functional diagnostic.

PRESENT indicates resource detection, not functional
verification.

SKIP indicates an optional check was unavailable or
not performed.

FAIL indicates a diagnostic problem.

## API

POST /api/diagnostics

Supported profiles are core and environment.

The request schema rejects unknown fields.

Clients cannot specify executable commands, arbitrary
filesystem paths or network addresses.

## Resource Protection

Only one diagnostic operation can run per server process.

A five-second cooldown follows each completed operation.

The graphical run button is disabled while a mathematical
document reports an active proof search.

Diagnostics and proof searches do not share a server-side
execution lock, so concurrent requests can still overlap.

## Database Safety

Database diagnostics use temporary SQLite storage.

Personal research databases are not migrated or modified.

PostgreSQL configuration is detected without connecting
to the configured database server.

## External Toolchains

Expensive active Lean and Mathlib compilation checks remain
explicit CLI operations.

## Report Export

Diagnostic reports can be exported as JSON.

Reports preserve component status, execution duration,
LOGOS version and the selected diagnostic profile.

## Verification Boundary

Diagnostics provide functional smoke tests.

They do not establish general kernel soundness or introduce
new mathematical inference rules.
