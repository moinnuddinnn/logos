# LOGOS Multi-Document Mathematical IDE

## Overview

LOGOS Studio supports multiple independent mathematical
documents within a common graphical workspace.

## Architecture

```text
Application shell
    |
    +-- Shared API health
    +-- Shared layout preferences
    +-- Document manager
          |
          +-- Mathematical document 1
          +-- Mathematical document 2
          +-- Mathematical document 3
          +-- Mathematical document 4
```

## Document Isolation

Every document maintains its own:

- Mathematical goal and premises.
- Mathematical mode.
- Search strategy and configuration.
- Validation state.
- Proof job and verification result.
- Research workspace interface.
- Proof presentation preferences.

Inactive documents remain mounted but hidden.

Asynchronous proof results belong to their originating
document, not the currently selected tab.

Documents with running proof jobs cannot be closed.

## Resource Limits

At most four mathematical documents may remain open.

This limits simultaneous editor and proof-rendering
resources.

## Layout

The explorer and inspector support mouse resizing
and keyboard resizing.

Arrow keys adjust separator positions.

Home and End select minimum and maximum panel widths.

Panels can be hidden and restored independently.

Layout preferences are stored in browser localStorage.

Invalid preferences fall back to safe defaults.

Narrow viewports use fixed-width or stacked layouts.

## Persistence

Open documents are session-based.

Reloading or closing Studio discards unsaved document state.

Important mathematical problems must be saved as
persistent workspace snapshots.

Completed proof attempts can be archived separately.

Layout preferences survive browser reloads.

## Mathematical Verification

Document management does not introduce mathematical
inference or modify existing certificates.

The independent LOGOS kernels remain authoritative.

## Testing

```sh
cd studio
npm run test:ide
npm run build
npm run test:e2e
```
