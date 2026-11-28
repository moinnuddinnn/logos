# Propositional parser

The parser consumes the existing token stream and returns immutable, structurally comparable AST nodes: `Atom`, `Constant`, `Not`, and `Binary`. `BinaryOp` identifies a connective. `parse` rejects trailing input and reports zero-based Unicode character offsets. Excessive recursive nesting is rejected with a parse error; arbitrary depth is not supported.

Grammar (highest precedence at the bottom):

```text
formula     = iff EOF
iff         = implication { IFF implication }
implication = disjunction [ IMPLIES implication ]
disjunction = conjunction { OR conjunction }
conjunction = unary { AND unary }
unary       = NOT unary | '(' iff ')' | IDENT | TRUE | FALSE
```

Implication associates right; conjunction, disjunction and biconditional associate left. Parentheses override precedence. For example `P -> Q -> R` means `P -> (Q -> R)`. `format_formula` outputs explicit binary parentheses and can use ASCII or Unicode. `walk` traverses preorder and `atoms` returns distinct identifiers. `format_tree` provides an indented rendering.

```python
from logos.parser import parse
from logos.logic import atoms, format_formula

formula = parse('P -> Q -> R')
assert atoms(formula) == {'P', 'Q', 'R'}
assert format_formula(formula, ascii=True) == '(P -> (Q -> R))'
```

Parsing does not establish validity. Semantic evaluation is the next milestone.
