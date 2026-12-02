# LOGOS Doctor

## Overview

LOGOS Doctor provides integrated environment diagnostics
for the mathematical reasoning engine, external theorem
provers, databases and Studio.

## Usage

    logos doctor
    logos doctor --core-only
    logos doctor --json
    logos doctor --toolchains --mathlib

## Diagnostic States

| Status | Meaning |
|---|---|
| PASS | Diagnostic completed successfully |
| PRESENT | Resource detected but not functionally tested |
| SKIP | Optional component unavailable |
| FAIL | Diagnostic detected a problem |

## Mathematical Verification

Core diagnostics generate certificates for:

- Propositional logic.
- First-order logic.
- Peano arithmetic.
- Recursive arithmetic.

Each certificate is independently verified against
its intended mathematical goal.

The verifier must reject a mismatched goal.

These diagnostics are smoke tests, not mathematical
proofs of kernel soundness.

## Database Safety

SQLite diagnostics use an isolated temporary database.

The diagnostic checks Alembic migrations, project
creation, snapshot persistence and database reopening.

Personal research databases are not modified.

PostgreSQL configuration is detected without connecting
to the configured database server.

## External Toolchains

The --toolchains option actively checks Lean and Lake.

The --mathlib option compiles a fixed mathematical example.

External tools may invoke their normal dependency
provisioning mechanisms.

## Neural Infrastructure

ANN and RL checkpoint diagnostics are presence checks.

Checkpoint availability does not establish model
correctness or mathematical reasoning performance.

## Live Studio API

Start Studio:

    bash scripts/studio.sh

In a separate terminal:

    logos doctor --core-only --api-port 5173

The Studio frontend proxies requests to the actual API.

Alternatively, specify the backend port printed during
Studio startup.

Port 8000 may be occupied by unrelated local services.
Do not terminate unrelated services to run LOGOS.

## Machine-Readable Reports

    logos doctor --json > doctor-report.json

Reports include diagnostic status, execution duration,
LOGOS version and overall success.

Unexpected exception messages are redacted to reduce
accidental exposure of sensitive information.

## Exit Codes

- 0: No failed diagnostics.
- 1: One or more diagnostics failed.
- 2: Invalid command-line arguments.

## Verification Boundary

LOGOS Doctor does not introduce mathematical inference
rules or modify independent mathematical kernels.
