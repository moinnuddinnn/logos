# LOGOS Persistent Mathematical Research Workspace

## Overview

LOGOS Studio provides persistent mathematical projects,
validated problem snapshots and research notes.

The storage infrastructure uses SQLAlchemy 2, Alembic
and SQLite.

## Architecture

```text
LOGOS Studio
      |
FastAPI workspace API
      |
Shared Problem validator
      |
Workspace repository
      |
SQLAlchemy
      |
SQLite database
```

## Database Schema

### Projects

- Unique project identifier.
- Project name.
- UTC creation timestamp.

### Mathematical snapshots

- Unique snapshot identifier.
- Parent project identifier.
- Snapshot title.
- Research notes.
- Mathematical problem configuration.
- UTC creation timestamp.

## Mathematical Problem Configuration

Each snapshot preserves:

- Mathematical goal.
- Premises.
- Mathematical theory.
- Search strategy.
- Search depth and work budget.
- Neural search parameters.
- Lean verification preference.
- Mathlib search configuration.

Snapshots are immutable while retained.
Saving an edited problem creates a new snapshot.

## Database Location

Default:

    ~/.local/share/logos/workspace.sqlite3

LOGOS respects XDG_DATA_HOME when configured.

The LOGOS_WORKSPACE_DB environment variable overrides
the complete database path.

Local databases must not be committed to Git.

## Database Migrations

Alembic manages schema evolution.

Initial revision:

    0001_workspace

Migrations are applied when the workspace repository
first opens the database.

The current implementation assumes a single local
Studio API process.

## Mathematical Verification Boundary

A stored mathematical problem is not necessarily
a verified theorem.

The storage layer does not perform mathematical inference.

All problems submitted through the workspace API
are validated using the shared Problem model.

Loading a snapshot invalidates any previously displayed
proof result.

Existing mathematical verification kernels remain
authoritative.

## PostgreSQL Compatibility

SQLAlchemy reduces database-specific coupling.

SQLite is currently the implemented database backend.

PostgreSQL requires additional connection configuration,
a PostgreSQL driver and integration testing.

PostgreSQL compatibility has not yet been certified.

## Testing

```sh
python -m pytest -q tests/test_workspace_storage.py
python -m pytest -q tests/test_workspace_api.py

cd studio
npm run build
npm run test:e2e
```

Database tests use isolated temporary databases.

Browser regression tests use an independent SQLite database,
not the user's personal mathematical research database.

## Future Development

Block 30B:

- Persistent proof-search attempts.
- Verified certificate archival.
- Proof fingerprints.
- Historical verification reports.
- Independent certificate reverification.

Block 30C:

- Project import and export.
- Database backups.
- PostgreSQL integration testing.
