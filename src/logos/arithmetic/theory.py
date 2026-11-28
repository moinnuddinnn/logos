"""Explicit arithmetic theories and syntactic validation of induction instances."""
from logos.logic.ast import BinaryOp
from logos.logic.first_order import (
    Conn,
    FOLError,
    Fun,
    Quant,
    Quantifier,
    alpha_equivalent,
    free_variables,
    instantiate,
    signature,
)
from logos.parser.first_order import parse_formula

ZERO = Fun('zero')
AXIOMS = tuple(map(parse_formula, (
    'forall x. !(succ(x) = zero)',
    'forall x. forall y. (succ(x)=succ(y) -> x=y)',
    'forall x. add(x,zero)=x',
    'forall x. forall y. add(x,succ(y))=succ(add(x,y))',
    'forall x. mul(x,zero)=zero',
    'forall x. forall y. mul(x,succ(y))=add(mul(x,y),x)',
)))
THEORIES = ('pa', 'recursive')


def succ(term):
    return Fun('succ', (term,))


def forall(variable, body):
    return Quant(Quantifier.FORALL, variable, body)


def base_axioms(theory):
    if theory not in THEORIES:
        raise FOLError('Unknown arithmetic theory')
    return AXIOMS if theory == 'pa' else AXIOMS[2:]


def validate_formula(formula):
    predicates, functions = signature(formula)
    allowed = {'zero': 0, 'succ': 1, 'add': 2, 'mul': 2}
    if predicates or any(allowed.get(name) != arity for name, arity in functions.items()):
        raise FOLError('Expected arithmetic signature: zero, succ/1, add/2, mul/2')
    if free_variables(formula):
        raise FOLError('Arithmetic formulas must be closed')


def induction_instance(goal):
    """Build (P(0) & forall x(P(x)->P(S(x)))) -> forall x P(x)."""
    if not isinstance(goal, Quant) or goal.kind != Quantifier.FORALL:
        raise FOLError('Induction requires universal formula')
    x = goal.variable
    step = forall(x, Conn(BinaryOp.IMPLIES, goal.body, instantiate(goal, succ(x))))
    return Conn(BinaryOp.IMPLIES, Conn(BinaryOp.AND, instantiate(goal, ZERO), step), goal)


def is_induction(formula):
    """Recognize closed instances, including universal closure of parameters."""
    body = formula
    while isinstance(body, Quant) and body.kind == Quantifier.FORALL:
        body = body.body
    if not isinstance(body, Conn) or body.op != BinaryOp.IMPLIES:
        return False
    if not isinstance(body.right, Quant) or body.right.kind != Quantifier.FORALL:
        return False
    return alpha_equivalent(body, induction_instance(body.right))


def validate_premises(premises, theory):
    allowed = base_axioms(theory)
    for premise in premises:
        validate_formula(premise)
        if not any(alpha_equivalent(premise, a) for a in allowed) and (
            theory != 'pa' or not is_induction(premise)
        ):
            raise FOLError('Certificate contains a premise outside the selected theory')
