# LOGOS Mathematical Command Palette

## Overview

LOGOS Studio provides searchable mathematical commands,
mode-aware symbol insertion and keyboard shortcuts.

The command system reuses the existing mathematical
verification and persistence operations.

## Shortcuts

| Shortcut | Action |
|---|---|
| Ctrl+Shift+P | Command palette |
| Ctrl+Shift+M | Mathematical symbol palette |
| Ctrl+Enter | Prove current theorem |
| Ctrl+S | Save mathematical snapshot |
| Ctrl+Alt+N | New mathematical document |
| Alt+1 through Alt+4 | Switch document by position |
| Escape | Close palette |
| Arrow Up / Down | Navigate palette |
| Enter | Execute selected command |

Browser or operating-system shortcuts can intercept some
keyboard combinations. Toolbar controls remain available.

## Document Isolation

Keyboard commands are handled only by the active document.

Inactive documents do not register keyboard command handlers.

Proof searches remain associated with their originating
mathematical documents.

## Mathematical Symbols

The symbol palette adapts to the selected mathematical mode.

Propositional logic exposes logical connectives and constants.

First-order logic and arithmetic expose quantifiers,
equality, arithmetic operators and mathematical templates.

Mathlib mode adds selected natural-number library functions
and predicates.

The inserted templates are editable plain text, not a
second mathematical parser or verification engine.

## Editor Integration

Mathematical symbols are inserted at the primary Monaco
selection or cursor.

Insertion participates in Monaco undo history.

Read-only proof-search mode prevents symbol insertion.

## Persistence

The save command invokes the existing validated mathematical
snapshot operation.

Missing project or title information opens the research
workspace rather than creating an incomplete record.

## Verification Boundary

Commands do not introduce mathematical inference rules.

Proof commands use the existing independently verified
mathematical search and certificate infrastructure.

## Testing

    cd studio
    npm run test:commands
    npm run build
    npm run test:e2e
