# LOGOS Mathematical Workspace Portability

## Database Backends

SQLite is the default local database.

PostgreSQL is an optional backend using SQLAlchemy
and Psycopg 3.

Both backends use the same Alembic migration history.

## Configuration

Default SQLite database:

    ~/.local/share/logos/workspace.sqlite3

Custom SQLite database:

    LOGOS_WORKSPACE_DB=/path/to/workspace.sqlite3

PostgreSQL:

    LOGOS_WORKSPACE_URL=postgresql+psycopg://USER:PASSWORD@HOST/DB

Configure only one backend at a time.

Do not commit database credentials to Git.

The Studio API remains a local-only application.
PostgreSQL support does not introduce authentication,
multi-user collaboration or remote API security.

## Administration

```sh
python -m logos.storage.manage list

python -m logos.storage.manage export PROJECT_ID project.json

python -m logos.storage.manage import project.json

python -m logos.storage.manage backup workspace-backup.sqlite3
```

Exports and backups refuse to overwrite existing files.

Use PostgreSQL-native backup tools for PostgreSQL databases.

## Portable Project Format

The interchange format is logos-project-v1.

It preserves mathematical snapshots, notes, search
configuration, historical attempts and proof artifacts.

Projects and snapshots receive new identifiers during import.

Import is transactional. Invalid records cause rollback
of the entire imported project.

## Imported Proofs

Imported attempts are marked IMPORTED.

External verification claims are not trusted.

Original claims remain available in the historical report.

SHA-256 fingerprints establish artifact consistency,
not mathematical validity or authenticity.

Imported LOGOS certificates must undergo independent
verification against their saved mathematical problem.

Imported Lean source is never automatically executed.

## Limits

- 32 MB per portable project.
- 500 mathematical snapshots.
- 2,000 historical attempts.
- 4 MB per certificate or Lean source.

## PostgreSQL Testing

GitHub Actions starts an isolated PostgreSQL service.

Integration tests create uniquely named temporary schemas.

Do not configure LOGOS_TEST_POSTGRES_URL to use a
production or personal research database.

## Current Limitations

Project import and export are currently CLI operations.

Large projects exceeding the interchange limits require
a database-native backup or a future streaming format.

Concurrent multi-process migrations are not supported.

Database selection does not automatically transfer
existing projects between databases.
