import pytest

from logos.logic.first_order import FOLError
from logos.parser.first_order import parse_formula as f
from logos.search.fol_prover import prove
from logos.verification.fol_kernel import verify


@pytest.mark.parametrize(('goal', 'premises'), [
    ('Q(a)', ('forall x. P(x) -> Q(x)', 'P(a)')),
    ('forall x. P(x) -> P(x)', ()),
    ('exists x. P(x)', ('P(f(a))',)),
    ('exists x. Q(x)', ('exists x. P(x)', 'forall x. P(x) -> Q(x)')),
    ('forall x. P(x) -> Q(x)', ('forall y. P(y) -> Q(y)',)),
    ('forall x. x=x', ()),
    ('b=a', ('a=b',)),
    ('a=c', ('a=b', 'b=c')),
    ('P(f(b))', ('a=b', 'P(f(a))')),
    ('P(a) & Q(a)', ('P(a)', 'Q(a)')),
    ('P(a) | Q(a)', ('P(a)',)),
    ('P(a) <-> Q(a)', ('P(a) -> Q(a)', 'Q(a) -> P(a)')),
    ('R(a)', ('P(a) | Q(a)', 'P(a) -> R(a)', 'Q(a) -> R(a)')),
    ('!P(a)', ('P(a) -> Q(a)', '!Q(a)')),
    ('exists x. x=x', ()),
    ('Q(a)', ('P(a)', '!P(a)')),
    ('Q(a)', ('!!Q(a)',)),
    ('Q(a)', ('P(a) <-> Q(a)', 'P(a)')),
    ('P(f(?z))', ('forall x. P(x)',)),
    ('exists x. P(x)', ('P(f(?z))',)),
    ('P(a) | !P(a)', ()),
    ('forall x. exists y. x=y', ()),
])
def test_proofs(goal, premises):
    goal, premises = f(goal), tuple(map(f, premises))
    result = prove(goal, premises)
    assert result.proof is not None, result
    assert verify(result.proof, premises, goal) > 0


def test_unknown_and_limits():
    assert prove(f('forall x. P(x)'), (f('P(a)'),), max_depth=3).proof is None
    assert prove(f('Q(a)'), (f('exists x. Q(x)'),), max_depth=3).proof is None
    result = prove(f('forall x. x=x'), max_work=1)
    assert result.proof is None and 'work' in result.reason
    assert prove(f('forall x. x=x'), max_depth=0).proof is None
    with pytest.raises(FOLError):
        prove(f('P(a)'), max_depth=17)
    with pytest.raises(FOLError):
        prove(f('P(a)'), max_work=0)
    with pytest.raises(FOLError):
        prove(f('P(a)'), (f('P(a,b)'),))
