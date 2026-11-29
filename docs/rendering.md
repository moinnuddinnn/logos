# LOGOS Mathematical Rendering

## Overview

LOGOS separates mathematical syntax, proof verification and
mathematical presentation.

The rendering layer transforms parsed immutable abstract syntax
trees into Unicode and LaTeX representations.

## Architecture

```text
Mathematical source
        |
      Parser
        |
       AST
        |
 Mathematical renderer
    /          \
 Unicode      LaTeX
                 |
               KaTeX
```

## Supported Features

- Propositional connectives.
- Universal and existential quantifiers.
- First-order predicates and functions.
- Equality.
- Natural-number compression.
- Arithmetic addition and multiplication.
- Operator precedence and associativity.
- Bound and free variable representation.
- LaTeX-safe identifiers.

## Examples

| Canonical syntax | Mathematical presentation |
|---|---|
| `!(P & Q)` | `¬(P ∧ Q)` |
| `forall x. P(x)` | `∀ x, P(x)` |
| `succ(succ(zero))` | `2` |
| `add(x,y)` | `x + y` |
| `mul(add(x,y),z)` | `(x + y) × z` |

Arithmetic presentation is enabled in Peano arithmetic,
recursive arithmetic and Mathlib modes.

General first-order logic retains uninterpreted function symbols.

## Programmatic API

```python
from logos.logic.render import render_formula

result = render_formula("2+2=4", "pa")

print(result["unicode"])
print(result["latex"])
```

## HTTP API

POST /api/preview accepts the existing Problem request schema
and returns validated Unicode and LaTeX presentation data.

The original POST /api/validate endpoint remains unchanged.

## Proof Presentation

Verified proof results may contain an additional rendering map.

The rendering map is separate from the original certificate.

Exported certificates retain their existing canonical syntax
and verification requirements.

The mathematical renderer does not establish theorem validity.

## Resource Limits

Proof rendering is limited to 512 distinct formula renderings,
4096 traversal iterations and a bounded source-character budget.

Individual formulas are limited to 4000 source characters.

Unavailable renderings fall back to the original representation.

## Testing

```sh
python -m pytest -q tests/test_math_render.py
python -m pytest -q tests/test_studio_api.py
```

Browser rendering is tested using Playwright.
