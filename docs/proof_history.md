# LOGOS Persistent Mathematical Proof History

## Overview

LOGOS supports explicit archival of completed proof jobs
against immutable mathematical problem snapshots.

Successful and unsuccessful proof searches can be preserved.

## Provenance

The server records the original mathematical request.
The archived job must match the complete snapshot configuration.

Clients cannot supply their own claimed proof results.

## Artifact Fingerprints

JSON certificates receive SHA-256 fingerprints computed from
sorted, compact UTF-8 JSON serialization.

Lean source fingerprints are computed from UTF-8 source text.

Fingerprints detect artifact changes but do not establish
mathematical validity or authenticity.

## Independent Reverification

Archived LOGOS certificates can be rechecked against their
original goal, premises and arithmetic theory.

A successfully restored result records a fresh LOGOS kernel
verification.

Historical Lean verification does not imply a fresh Lean check.

Mathlib source can be archived and exported but is not executed
by the historical certificate restoration endpoint.

## Database Schema

Migration 0002_proof_history introduces proof_attempts.

The composite primary key consists of snapshot_id and job_id.

Repeated archival requests are idempotent.

Deleting a snapshot also deletes its associated proof history.

## Usage

1. Save a mathematical snapshot.
2. Run proof search using the same problem configuration.
3. Open History for that snapshot.
4. Archive the current completed attempt.
5. Inspect historical attempts.
6. Reverify and restore an available LOGOS certificate.

Jobs must be archived before they expire from the in-memory queue.

Archival is explicit rather than automatic.

## Scientific Reproducibility

Historical records preserve search parameters and execution
duration, but do not guarantee identical execution environments.

Future versions will record model checkpoints, dependency
versions, theorem indexes and additional experiment metadata.

## Verification Boundary

The storage layer does not establish theoremhood.
Existing independent mathematical verification kernels
remain authoritative.
