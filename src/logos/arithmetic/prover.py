"""Bounded proof-producing rewriting and induction over explicit PA premises."""
from dataclasses import dataclass

from logos.arithmetic.theory import (
    ZERO,
    base_axioms,
    forall,
    induction_instance,
    succ,
    validate_formula,
    validate_premises,
)
from logos.logic.ast import BinaryOp
from logos.logic.first_order import (
    Conn,
    Eq,
    FOLError,
    Fun,
    Quant,
    Quantifier,
    Var,
    alpha_equivalent,
    instantiate,
    walk,
)
from logos.parser.first_order import parse_formula
from logos.verification.fol_kernel import ProofNode, verify


@dataclass(frozen=True)
class Result:
    proof: ProofNode | None
    premises: tuple
    work: int
    reason: str = ''


class Exhausted(Exception):
    pass


def node(formula, rule, *children, **kwargs):
    return ProofNode(formula, rule, children, **kwargs)


def refl(term):
    return node(Eq(term, term), 'eq_refl')


def sym(proof):
    return node(Eq(proof.formula.right, proof.formula.left), 'eq_sym', proof)


def trans(a, b):
    return node(Eq(a.formula.left, b.formula.right), 'eq_trans', a, b)


def chain(proofs):
    if len(proofs) == 1:
        return proofs[0]
    mid = len(proofs) // 2
    return trans(chain(proofs[:mid]), chain(proofs[mid:]))


def inst(proof, term):
    return node(instantiate(proof.formula, term), 'forall_elim', proof, term=term)


def match(pattern, target, variables, bindings):
    if isinstance(pattern, Var) and pattern in variables:
        return bindings.setdefault(pattern, target) == target
    if isinstance(pattern, Fun) and isinstance(target, Fun):
        return (pattern.name == target.name and len(pattern.args) == len(target.args)
                and all(match(a, b, variables, bindings) for a, b in zip(pattern.args, target.args)))
    return pattern == target


def rewrite_at_root(term, proof):
    formula = proof.formula
    variables = []
    while isinstance(formula, Quant) and formula.kind == Quantifier.FORALL:
        variables.append(formula.variable)
        formula = formula.body
    if not isinstance(formula, Eq):
        return None
    bindings = {}
    if not match(formula.left, term, variables, bindings):
        return None
    if any(v not in bindings for v in variables):
        return None
    for v in variables:
        proof = inst(proof, bindings[v])
    return proof if proof.formula.left != proof.formula.right else None


def lift(term, index, proof):
    """Congruence derived via equality substitution, not a new trusted rule."""
    var = Var('rewrite_hole')  # search terms are ground after introducing binders
    args = list(term.args)
    args[index] = var
    template = Eq(term, Fun(term.name, tuple(args)))
    args[index] = proof.formula.right
    return node(Eq(term, Fun(term.name, tuple(args))), 'eq_subst', proof, refl(term),
                template=template, variable=var)


class Search:
    def __init__(self, theory, max_work):
        self.theory = theory
        self.premises = list(base_axioms(theory))
        self.rules = [node(a, 'hyp') for a in self.premises]
        self.max_work = max_work
        self.work = 0
        self.counter = 0

    def tick(self):
        if self.work >= self.max_work:
            raise Exhausted('Arithmetic work budget exhausted')
        self.work += 1

    def fresh(self):
        self.counter += 1
        return Fun(f'arith_eigen_{self.counter}')

    def step(self, term, rules):
        self.tick()
        if sum(1 for _ in walk(term)) > 512:
            raise Exhausted('Arithmetic term size limit exceeded')
        for rule in rules:
            self.tick()
            proof = rewrite_at_root(term, rule)
            if proof is not None:
                return proof
        if isinstance(term, Fun):
            for i, arg in enumerate(term.args):
                proof = self.step(arg, rules)
                if proof is not None:
                    return lift(term, i, proof)
        return None

    def normalize(self, term, rules):
        proofs = []
        seen = {term}
        while True:
            proof = self.step(term, rules)
            if proof is None:
                return chain(proofs) if proofs else refl(term)
            term = proof.formula.right
            if term in seen or len(proofs) >= 48:
                raise Exhausted('Arithmetic rewrite limit or cycle')
            seen.add(term)
            proofs.append(proof)

    def equality(self, goal, rules):
        if goal.left == goal.right:
            return refl(goal.left)
        a = self.normalize(goal.left, rules)
        b = self.normalize(goal.right, rules)
        if a.formula.right == b.formula.right:
            return trans(a, sym(b))
        return None

    def induction(self, goal, rules, parameters):
        if not isinstance(goal.body, Eq):
            return None
        base = self.equality(instantiate(goal, ZERO), rules)
        if base is None:
            return None
        parameter = self.fresh()
        hyp = instantiate(goal, parameter)
        conclusion = instantiate(goal, succ(parameter))
        step = self.equality(conclusion, [node(hyp, 'hyp'), *rules])
        if step is None:
            return None
        step_formula = forall(goal.variable, Conn(BinaryOp.IMPLIES, goal.body,
                                                 instantiate(goal, succ(goal.variable))))
        step = node(step_formula, 'forall_intro',
                    node(Conn(BinaryOp.IMPLIES, hyp, conclusion), 'imp_intro', step),
                    term=parameter)
        # Generalize outer eigenconstants before admitting the schema as a premise.
        def generalize(term):
            if term in mapping:
                return mapping[term]
            return Fun(term.name, tuple(map(generalize, term.args))) if isinstance(term, Fun) else term

        used = {v.name for v in walk(goal) if isinstance(v, Var)} | {goal.variable.name}
        mapping = {}
        for i, p in enumerate(parameters):
            name = f'pa_param_{i}'
            while name in used:
                name += '_'
            used.add(name)
            mapping[p] = Var(name)
        generic = forall(goal.variable, Eq(generalize(goal.body.left), generalize(goal.body.right)))
        schema = induction_instance(generic)
        for v in reversed(tuple(mapping.values())):
            schema = forall(v, schema)
        validate_premises((schema,), self.theory)
        if schema not in self.premises:
            self.premises.append(schema)
        axiom = node(schema, 'hyp')
        for p in parameters:
            axiom = inst(axiom, p)
        antecedent = node(axiom.formula.left, 'and_intro', base, step)
        return node(goal, 'imp_elim', axiom, antecedent)

    def solve(self, goal, rules, parameters=()):
        self.tick()
        for rule in rules:
            if alpha_equivalent(goal, rule.formula):
                return rule
        if isinstance(goal, Eq):
            return self.equality(goal, rules)
        if isinstance(goal, Quant) and goal.kind == Quantifier.FORALL:
            parameter = self.fresh()
            inner = self.solve(instantiate(goal, parameter), rules, (*parameters, parameter))
            if inner is not None:
                return node(goal, 'forall_intro', inner, term=parameter)
            if self.theory == 'pa':
                return self.induction(goal, rules, parameters)
        return None


def prove(goal, *, theory='pa', max_work=20000):
    validate_formula(goal)
    if type(max_work) is not int or not 1 <= max_work <= 200000:
        raise FOLError('max_work must be between 1 and 200000')
    search = Search(theory, max_work)
    try:
        proof = search.solve(goal, search.rules)
        if proof is None and theory == 'pa':
            # Derive two useful lemmas from PA, then use them as proven rewrite rules.
            lemmas = []
            for text in ('forall x. add(zero,x)=x',
                         'forall x. forall y. add(succ(x),y)=succ(add(x,y))'):
                lemma = search.solve(parse_formula(text), search.rules)
                if lemma is not None:
                    lemmas.append(lemma)
            proof = search.solve(goal, [*search.rules, *lemmas])
    except Exhausted as exc:
        return Result(None, tuple(search.premises), search.work, str(exc))
    premises = tuple(search.premises)
    if proof is not None:
        validate_premises(premises, theory)
        verify(proof, premises, goal)
    return Result(proof, premises, search.work, '' if proof else 'No supported derivation found')


def normalize(term, *, theory='pa', max_work=20000):
    validate_formula(Eq(term, term))
    if type(max_work) is not int or not 1 <= max_work <= 200000:
        raise FOLError('max_work must be between 1 and 200000')
    search = Search(theory, max_work)
    premises = tuple(search.premises)
    try:
        proof = search.normalize(term, search.rules)
    except Exhausted as exc:
        return Result(None, premises, search.work, str(exc))
    verify(proof, premises, proof.formula)
    return Result(proof, premises, search.work)
