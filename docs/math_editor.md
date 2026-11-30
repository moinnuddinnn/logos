# LOGOS Intelligent Mathematical Editor

## Overview

The LOGOS Studio mathematical editor provides deterministic,
mode-aware completion and documentation for formal mathematical
expressions.

The editor is built using Monaco and an independent mathematical
language service implemented in TypeScript.

## Architecture

```text
Mathematical language service
            |
    Completion provider
    Hover provider
    Language configuration
            |
        Monaco Editor
            |
         FastAPI
            |
     Mathematical parser
```

## Completion

Press Ctrl+Space to request mathematical suggestions manually.

Completion supports:

- Logical connective aliases.
- Unicode mathematical operators.
- Universal and existential quantifier snippets.
- Arithmetic function snippets.
- Theory-specific Mathlib vocabulary.
- Lexically visible quantified variables.

Suggestions do not automatically rewrite mathematical expressions.
Users explicitly accept completion items.

## Mathematical Modes

Propositional logic offers propositional connectives and truth constants.

First-order logic additionally supports quantifiers and function
notation. Arithmetic function names remain uninterpreted in
general first-order logic.

Peano arithmetic and recursive arithmetic expose their supported
natural-number function notation.

Mathlib mode exposes additional supported natural-number predicates
and functions, including Prime, Coprime, gcd and factorial.

## Variable Scope

The completion service identifies completed quantifier declarations
and tracks their enclosing parentheses.

Nested variable shadowing is supported.

This is a conservative lexical analysis intended for partially
written editor input. It is not a complete mathematical parser.

## Diagnostics

The backend remains responsible for mathematical syntax validation.

Python character offsets are translated into JavaScript UTF-16
offsets before Monaco diagnostic markers are constructed.

Invalid expressions remain rejected by the backend.

## Verification Boundary

Autocomplete suggestions do not establish mathematical validity.

Neither completion nor hover documentation introduces axioms,
inference rules or mathematical proof certificates.

All existing independent mathematical verification requirements
remain unchanged.

## Testing

```sh
cd studio
npm run test:language
npm run build
npm run test:e2e
```

The language service uses Node's built-in test runner and requires
no additional JavaScript testing dependencies.
