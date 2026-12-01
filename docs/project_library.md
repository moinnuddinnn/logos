# LOGOS Mathematical Project Library

## Overview

The centralized project library provides graphical access
to persistent mathematical research projects.

Saved mathematical snapshots can be opened in independent
document tabs without replacing existing mathematical work.

## Features

- Graphical project import and export.
- Searchable mathematical snapshot library.
- Opening saved problems in independent documents.
- Document renaming.
- Unsaved mathematical problem indicators.
- Shared project refresh across documents.
- Preservation of research notes.

## Architecture

Application shell
    |
    +-- Central project library
    |
    +-- Mathematical document manager
    |
    +-- Independent mathematical documents
            |
            +-- Mathematical editor
            +-- Research workspace
            +-- Proof history
            +-- Proof visualization

## Project Portability

Projects use the logos-project-v1 archive format.

The existing transactional portability engine handles
all imports and exports.

The upload endpoint enforces a 32 MB archive limit.

Export preserves the original backend archive bytes.

## Mathematical Verification

Imported verification claims are not trusted.

Historical certificates require independent reverification
before being displayed as verified mathematical proofs.

Opening a snapshot restores its mathematical problem,
not its historical proof result.

Imported Lean source is not automatically executed.

## Unsaved Problem Indicators

The document indicator compares the current mathematical
problem with its saved baseline.

It includes mathematical goals, assumptions, theories
and search configuration.

It does not track unsaved research-note edits, document
names or unarchived proof results.

## Document Lifecycle

Up to four mathematical documents can remain open.

Documents retain independent mathematical state while
switching tabs.

Documents are session-based and should be saved before
closing or reloading the application.

## Database Compatibility

SQLite and PostgreSQL remain supported through the
existing SQLAlchemy repository.

No database migration is required for this milestone.

## Testing

Backend:

    python -m pytest -q tests/test_workspace_api.py

Frontend:

    npm run test:draft
    npm run build
    npm run test:e2e
