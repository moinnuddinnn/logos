# Block 15: First-order predicate logic

LOGOS now has a distinct immutable syntax tree for first-order terms and formulas.
The original propositional engine, certificate schema, inference rules, datasets and
neural checkpoints are unchanged. This block is a syntax and binding layer, not a
quantified theorem prover or a first-order semantic evaluator.

## Grammar

```text
formula    := implication (IFF implication)*
implication:= disjunction (IMPLIES implication)?
disjunction:= conjunction (OR conjunction)*
conjunction:= unary (AND unary)*
unary      := NOT unary | quantifier identifier+ ('.' | ',') formula
            | '(' formula ')' | TRUE | FALSE | atomic
atomic     := predicate ['(' [term (',' term)*] ')'] | term '=' term
term       := product ('+' product)*
product    := term_atom (('*' | '×') term_atom)*
term_atom  := numeral | '(' term ')' | '?' identifier
            | identifier ['(' [term (',' term)*] ')']
numeral    := decimal natural number
quantifier := 'forall' | 'exists' | '∀' | '∃'
```

The quantifier body extends as far right as possible, stopping at a closing
parenthesis or the end of input. Use parentheses to limit its scope. Implication
associates right; the other binary operators associate left. Negation binds more
tightly than binary connectives. Both ASCII and Unicode connectives are supported.

Identifiers use ASCII letters, digits and underscores, beginning with a letter or
underscore. `forall`, `exists`, `true` and `false` are reserved. A bare term name
is a variable if declared by an enclosing binder, otherwise it is a constant.
Use `?x` for a variable outside a binder; a matching binder also binds `?x`.
Use `x()` for a constant named `x` inside a scope binding `x`. Constants are
zero-arity functions. Predicates and functions have separate namespaces and
consistent arity within each formula. Zero-arity predicates are allowed.
Arithmetic notation supports natural-number literals, addition and
multiplication. The original functional notation remains supported.

## Binding and substitution

`free_variables` identifies free occurrences, whereas `bound_variables` returns
all binder declarations (including vacuous ones). Alpha equivalence uses de
Bruijn indices for bound variable occurrences, preserving free variable names,
function symbols and predicate symbols. It is not semantic equivalence.

`substitute(formula, Var(name), term)` replaces only free occurrences of a
variable. When a binder could capture a variable of the replacement, it is
renamed to a deterministic fresh name before the substitution. For example:

```text
(forall y. R(?x, y))[?y/x] = (forall y_0. R(?y, y_0))
```

`instantiate` removes exactly one outer quantifier and substitutes into its body.
It is a syntactic operation, not an inference rule. In particular, instantiating
an existential formula does not justify a conclusion about any chosen witness.

## Commands

```sh
logos fol-parse 'forall x. (P(x) -> Q(x))' --tree --symbols
logos fol-parse 'forall x. exists y. R(x,y,?z)' --tree
logos fol-alpha 'forall x. P(x)' 'forall z. P(z)'
logos fol-substitute 'forall y. R(?x,y)' --var x --term '?y' --ascii
logos fol-instantiate 'forall x. P(f(x))' --term a
logos fol-parse 'forall x. add(x,zero) = x'
```

The parser caps token count at 1024 and nesting and AST depth at 64. These are
operational limits, not restrictions of first-order logic. Programmatically built
ASTs can be larger. The parser checks symbol arities per formula, not across a
whole theory; shared theory signatures and unification are future work.

## Next milestone

Extend proof certificates and kernel validation to quantified inference rules
with explicit eigenvariable and freshness conditions; then introduce term
unification with an occurs check. No quantified proof or neural inference is
claimed by this block.


## Block 23: Grouped Quantifiers

LOGOS supports grouped universal and existential quantifiers.

```text
∀ x y, R(x,y)
∃ x y z, R(x,y,z)
∀ x y, ∃ z, R(x,y,z)
```

Grouped quantifiers expand into nested quantifier nodes in the
existing immutable first-order abstract syntax tree.

For example:

```text
∀ x y, R(x,y)
```

is syntactically equivalent to:

```text
forall x. forall y. R(x,y)
```

Both periods and commas may delimit quantifier declarations.
Grouped binders must have distinct names. Nested quantifier
shadowing remains supported.

The original syntax, variable binding rules, signature checks,
proof certificates and verification kernels remain unchanged.

Typed quantifiers are not yet supported.
Arithmetic infix notation was subsequently introduced in Block 24.


## Block 24: Numerical Literals and Infix Arithmetic

LOGOS accepts conventional mathematical arithmetic notation:

```text
2 + 2 = 4
∀ x y, x + y = y + x
∀ x, x + 0 = x
∀ x y z, (x + y) * z = x*z + y*z
```

Numerical literals expand into successor terms over zero.

Addition and multiplication expand into the existing add and mul
function symbols. Multiplication binds more tightly than addition.
Both operators associate to the left.

Parentheses override arithmetic precedence.

The notation does not introduce new inference rules or axioms.
In general first-order logic, the arithmetic function symbols
remain uninterpreted unless appropriate assumptions are supplied.

Peano arithmetic and recursive arithmetic interpret these symbols
through their existing theory axioms.

### Resource limits

- Maximum individual numerical literal: 60.
- Maximum input tokens: 1024.
- Maximum AST depth: 64.
- Maximum expanded AST nodes: 4096.

Combined expressions remain subject to all parser and proof-search
limits, including limits on expanded certificate representations.

Negative numbers, decimals, division, exponentiation and typed
quantifiers are not currently supported in the new infix syntax.

Successful parsing does not guarantee that bounded proof search
will find a derivation.
