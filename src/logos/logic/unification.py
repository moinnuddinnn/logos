"""Robinson first-order term unification with an occurs check."""
from logos.logic.first_order import FOLError, Fun, Term, Var, term_variables, walk


class UnificationError(FOLError):
    """Terms have no finite first-order unifier."""


def apply(term: Term, bindings: dict[str, Term]) -> Term:
    """Apply a substitution simultaneously (unify returns solved bindings)."""
    if isinstance(term, Var):
        return bindings.get(term.name, term)
    return Fun(term.name, tuple(apply(arg, bindings) for arg in term.args))


def unify(left: Term, right: Term) -> dict[str, Term]:
    """Return an idempotent most general unifier or raise UnificationError."""
    arities: dict[str, int] = {}
    for term in (left, right):
        for node in walk(term):
            if isinstance(node, Fun) and arities.setdefault(node.name, len(node.args)) != len(node.args):
                raise UnificationError(f"Inconsistent arity for {node.name}")
    pending = [(left, right)]
    bindings: dict[str, Term] = {}
    while pending:
        a, b = pending.pop()
        a, b = apply(a, bindings), apply(b, bindings)
        if a == b:
            continue
        if isinstance(b, Var) and not isinstance(a, Var):
            a, b = b, a
        if isinstance(a, Var):
            if a.name in term_variables(b):
                raise UnificationError(f"Occurs check failed: {a.name}")
            update = {a.name: b}
            bindings = {name: apply(term, update) for name, term in bindings.items()}
            bindings[a.name] = b
        elif a.name != b.name or len(a.args) != len(b.args):
            raise UnificationError("Function symbol or arity mismatch")
        else:
            pending.extend(zip(a.args, b.args))
    return bindings
