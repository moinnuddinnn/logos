"""Bounded first-order natural deduction search; UNKNOWN is not invalidity."""
from dataclasses import dataclass

from logos.logic.ast import BinaryOp
from logos.logic.first_order import (
    Conn,
    Eq,
    FOLError,
    Formula,
    Fun,
    Neg,
    Pred,
    Quantifier,
    Truth,
    Var,
    alpha_key,
    free_variables,
    instantiate,
    substitute,
    term_variables,
    walk,
)
from logos.logic.unification import UnificationError, unify
from logos.verification.fol_kernel import (
    FOLProofError,
    ProofNode,
    check_signature,
    connective,
    quantified,
    verify,
)


@dataclass(frozen=True)
class Result:
    proof: ProofNode | None
    work: int
    depth: int
    reason: str = ''


class Exhausted(Exception):
    """Work budget exhausted."""


def _fresh(formulas):
    names = {n.name for f in formulas for n in walk(f) if isinstance(n, (Fun, Var))}
    i = 0
    while f'eigen_{i}' in names:
        i += 1
    return Fun(f'eigen_{i}')


def _terms(formulas, reserved=()):
    """Finite Herbrand-style candidate pool, plus genuinely free variables."""
    found = {}
    for formula in formulas:
        for node in walk(formula):
            if isinstance(node, Fun) and not term_variables(node):
                found[node] = None
        for name in sorted(free_variables(formula)):
            found[Var(name)] = None
    if not found:
        found[_fresh((*formulas, *reserved))] = None
    return tuple(found)


def _witness(quantifier, target):
    """Infer a direct atomic instance by unification, then check the exact result."""
    names = free_variables(quantifier) | free_variables(target)
    name = 'witness'
    while name in names:
        name += '_'
    variable = Var(name)
    pattern = instantiate(quantifier, variable)
    if isinstance(pattern, Pred) and isinstance(target, Pred):
        if pattern.name != target.name or len(pattern.args) != len(target.args):
            return None
        left, right = pattern.args, target.args
    elif isinstance(pattern, Eq) and isinstance(target, Eq):
        left, right = (pattern.left, pattern.right), (target.left, target.right)
    else:
        return None
    # A fresh wrapper makes all argument equations share a single substitution.
    used = {n.name for f in (pattern, target) for n in walk(f) if isinstance(n, Fun)}
    wrapper = 'unify_args'
    while wrapper in used:
        wrapper += '_'
    try:
        bindings = unify(Fun(wrapper, left), Fun(wrapper, right))
    except UnificationError:
        return None
    term = bindings.get(name)
    if term is not None and alpha_key(instantiate(quantifier, term)) == alpha_key(target):
        return term
    return None


def _abstract(formula, term, variable):
    """Replace matching ground term occurrences in quantifier-free templates."""
    def replace(t):
        if t == term:
            return variable
        if isinstance(t, Fun):
            return Fun(t.name, tuple(replace(a) for a in t.args))
        return t

    if isinstance(formula, Pred):
        return Pred(formula.name, tuple(replace(t) for t in formula.args))
    if isinstance(formula, Eq):
        return Eq(replace(formula.left), replace(formula.right))
    return formula


def prove(goal: Formula, premises: tuple[Formula, ...] = (), *,
          max_depth: int = 8, max_work: int = 20000) -> Result:
    if type(max_depth) is not int or not 0 <= max_depth <= 16:
        raise FOLError('max_depth must be between 0 and 16')
    if type(max_work) is not int or not 1 <= max_work <= 200000:
        raise FOLError('max_work must be between 1 and 200000')
    check_signature((goal, *premises))
    work = 0

    def tick():
        nonlocal work
        if work >= max_work:
            raise Exhausted
        work += 1

    def solve(target, context, depth, path):
        tick()
        key = alpha_key(target)
        state = (key, frozenset(alpha_key(f) for f in context))
        if state in path:
            return None
        path = path | {state}
        known = {alpha_key(f): ProofNode(f, 'hyp') for f in context}
        pool = _terms((target, *context), (goal, *premises))

        def add(formula, rule, kids, **kwargs):
            tick()
            k = alpha_key(formula)
            if k not in known:
                known[k] = ProofNode(formula, rule, kids, **kwargs)

        def direct():
            if key in known:
                return known[key]
            if target == Truth(True):
                return ProofNode(target, 'true_intro')
            if isinstance(target, Eq) and target.left == target.right:
                return ProofNode(target, 'eq_refl')
            bottom = known.get(alpha_key(Truth(False)))
            if bottom:
                return ProofNode(target, 'false_elim', (bottom,))
            return None

        result = direct()
        if result:
            return result
        # Saturate only a finite term pool and a bounded number of rounds.
        for _ in range(depth):
            size = len(known)
            snapshot = tuple(known.values())
            for p in snapshot:
                tick()
                f = p.formula
                if connective(f, BinaryOp.AND):
                    add(f.left, 'and_left', (p,))
                    add(f.right, 'and_right', (p,))
                elif connective(f, BinaryOp.IMPLIES):
                    q = known.get(alpha_key(f.left))
                    if q:
                        add(f.right, 'imp_elim', (p, q))
                elif connective(f, BinaryOp.IFF):
                    add(Conn(BinaryOp.IMPLIES, f.left, f.right), 'iff_left', (p,))
                    add(Conn(BinaryOp.IMPLIES, f.right, f.left), 'iff_right', (p,))
                elif isinstance(f, Neg):
                    q = known.get(alpha_key(f.operand))
                    if q:
                        add(Truth(False), 'not_elim', (p, q))
                    if isinstance(f.operand, Neg):
                        add(f.operand.operand, 'dne', (p,))
                elif quantified(f, Quantifier.FORALL):
                    witness = _witness(f, target)
                    terms = pool if witness is None else tuple(dict.fromkeys((witness, *pool)))
                    for t in terms:
                        add(instantiate(f, t), 'forall_elim', (p,), term=t)
                        if key in known:
                            return known[key]
                elif isinstance(f, Eq):
                    add(Eq(f.right, f.left), 'eq_sym', (p,))
                    for q in snapshot:
                        tick()
                        g = q.formula
                        if isinstance(g, Eq) and f.right == g.left:
                            add(Eq(f.left, g.right), 'eq_trans', (p, q))
                        # Goal-directed substitution for atomic targets only.
                        if isinstance(target, (Pred, Eq)) and isinstance(g, type(target)):
                            used = free_variables(g) | free_variables(target) | term_variables(f.left) | term_variables(f.right)
                            name = 'sub'
                            while name in used:
                                name += '_'
                            var = Var(name)
                            template = _abstract(g, f.left, var)
                            if alpha_key(substitute(template, var, f.right)) == key:
                                add(target, 'eq_subst', (p, q), template=template, variable=var)
                result = direct()
                if result:
                    return result
            if len(known) == size:
                break
        if depth == 0:
            return None

        def sub(f, ctx=context):
            return solve(f, ctx, depth - 1, path)

        if connective(target, BinaryOp.IMPLIES):
            p = sub(target.right, (*context, target.left))
            if p:
                return ProofNode(target, 'imp_intro', (p,))
        if connective(target, BinaryOp.AND):
            a, b = sub(target.left), sub(target.right)
            if a and b:
                return ProofNode(target, 'and_intro', (a, b))
        if connective(target, BinaryOp.OR):
            for f, rule in ((target.left, 'or_left'), (target.right, 'or_right')):
                p = sub(f)
                if p:
                    return ProofNode(target, rule, (p,))
        if connective(target, BinaryOp.IFF):
            a = sub(Conn(BinaryOp.IMPLIES, target.left, target.right))
            b = sub(Conn(BinaryOp.IMPLIES, target.right, target.left))
            if a and b:
                return ProofNode(target, 'iff_intro', (a, b))
        if isinstance(target, Neg):
            p = sub(Truth(False), (*context, target.operand))
            if p:
                return ProofNode(target, 'not_intro', (p,))
        if quantified(target, Quantifier.FORALL):
            term = _fresh((target, *context, goal, *premises))
            p = sub(instantiate(target, term))
            if p:
                return ProofNode(target, 'forall_intro', (p,), term=term)
        if quantified(target, Quantifier.EXISTS):
            witnesses = tuple(w for p in known.values()
                              if (w := _witness(target, p.formula)) is not None)
            for term in dict.fromkeys((*witnesses, *pool)):
                p = sub(instantiate(target, term))
                if p:
                    return ProofNode(target, 'exists_intro', (p,), term=term)
        for p in tuple(known.values()):
            tick()
            f = p.formula
            if target == Truth(False) and isinstance(f, Neg):
                q = sub(f.operand)
                if q:
                    return ProofNode(target, 'not_elim', (p, q))
            if connective(f, BinaryOp.IMPLIES) and alpha_key(f.right) == key:
                q = sub(f.left)
                if q:
                    return ProofNode(target, 'imp_elim', (p, q))
            if quantified(f, Quantifier.EXISTS):
                term = _fresh((target, f, *context, goal, *premises))
                q = sub(target, (*context, instantiate(f, term)))
                if q:
                    return ProofNode(target, 'exists_elim', (p, q), term=term)
            if connective(f, BinaryOp.OR):
                a = sub(target, (*context, f.left))
                b = sub(target, (*context, f.right))
                if a and b:
                    return ProofNode(target, 'or_elim', (p, a, b))
        if target != Truth(False) and not isinstance(target, Neg):
            p = sub(Truth(False), (*context, Neg(target)))
            if p:
                negated = ProofNode(Neg(Neg(target)), 'not_intro', (p,))
                return ProofNode(target, 'dne', (negated,))
        return None

    for depth in range(max_depth + 1):
        try:
            proof = solve(goal, premises, depth, frozenset())
            if proof:
                try:
                    verify(proof, premises, goal)
                except FOLProofError as exc:
                    # Resource-limited verification never grants acceptance.
                    if 'resource limit' not in str(exc):
                        raise
                    return Result(None, work, depth, str(exc))
                return Result(proof, work, depth)
        except Exhausted:
            return Result(None, work, depth, 'Search work exhausted')
    return Result(None, work, max_depth, 'Search depth exhausted')
