# LOGOS Runtime Security and Reliability

## Deployment Boundary

LOGOS Studio is a local mathematical research application.

The production launcher binds exclusively to loopback.

It is not an authenticated multi-user internet service.

## Proof Execution

Studio proof jobs run through fixed CLI argument lists.

Subprocess output is collected with an eight-million-byte
limit.

Returned diagnostic text remains bounded.

Oversized output is rejected rather than accepted as a proof.

POSIX subprocess groups are terminated on timeout.

These controls do not constitute operating-system sandboxing
or a hard process memory quota.

## HTTP Resource Limits

Ordinary mathematical API request bodies are limited to 2 MiB.

Project imports retain the existing 32 MB streaming limit.

Mathematical field validation remains independently enforced.

These are per-request limits, not global connection limits.

## Proof Job Lifecycle

Unexpected worker exceptions produce terminal ERROR records.

Failed executor submissions do not leave orphan queued jobs.

Proof execution failures do not grant verification status.

## Diagnostics Coordination

Graphical diagnostics cannot begin while queued or running
Studio proof jobs exist.

New Studio proof jobs are rejected during diagnostics.

Coordination applies within one API server process.

Independent CLI processes and historical reverification
operations are outside this coordinator.

## Mathematical Integrity

Existing independent mathematical verification kernels
remain authoritative.

Imported proof claims require independent verification.

Certificate fingerprints detect artifact inconsistency
but do not establish theoremhood.

## Database Safety

Existing SQLAlchemy transactions, migration checks and
snapshot constraints remain unchanged.

Diagnostic databases are temporary and isolated.

## Production Testing

Selected existing Playwright tests execute against the
compiled production frontend and actual mathematical API.

## Performance Baselines

The scientific benchmark engine measures:

- Verified proof success.
- Countermodel correctness.
- Search work.
- Elapsed execution time.
- Proof fingerprints and proof length.
- Optional traced Python allocations.

Memory-profiled measurements must not be compared directly
with uninstrumented execution times.

## Limitations

This is targeted runtime hardening, not a comprehensive
security certification or penetration test.

External Lean toolchains, native libraries, total process
memory, multiple API workers and untrusted local users
require additional isolation mechanisms.
