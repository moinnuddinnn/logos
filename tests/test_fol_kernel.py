import pytest

from logos.logic.first_order import Var
from logos.parser.first_order import parse_formula as f
from logos.parser.first_order import parse_term as t
from logos.verification.fol_kernel import FOLProofError, ProofNode, verify


def n(formula, rule='hyp', *kids, **metadata):
    return ProofNode(f(formula), rule, kids, **metadata)


def check(proof, *premises):
    return verify(proof, tuple(map(f, premises)), proof.formula)


def test_forall_elimination_capture_avoiding():
    p = n('forall x. forall y. R(x,y)')
    proof = n('forall z. R(?y,z)', 'forall_elim', p, term=t('?y'))
    assert check(proof, 'forall x. forall y. R(x,y)') == 2
    bad = n('forall y. R(y,y)', 'forall_elim', p, term=t('?y'))
    with pytest.raises(FOLProofError):
        check(bad, 'forall x. forall y. R(x,y)')


def test_forall_intro_and_freshness():
    inner = n('P(a) -> P(a)', 'imp_intro', n('P(a)'))
    proof = n('forall x. P(x) -> P(x)', 'forall_intro', inner, term=t('a'))
    assert check(proof) == 3
    bad = n('forall x. P(x)', 'forall_intro', n('P(a)'), term=t('a'))
    with pytest.raises(FOLProofError):
        check(bad, 'P(a)')
    # Freshness also applies to the conclusion, even for a vacuous binder.
    bad = n('forall x. a=a', 'forall_intro', n('a=a', 'eq_refl'), term=t('a'))
    with pytest.raises(FOLProofError):
        check(bad)


def test_existential_rules():
    p = n('exists x. P(x)')
    inner = n('exists z. P(z)', 'exists_intro', n('P(a)'), term=t('a'))
    proof = n('exists z. P(z)', 'exists_elim', p, inner, term=t('a'))
    assert check(proof, 'exists x. P(x)') == 4
    bad = n('P(a)', 'exists_elim', p, n('P(a)'), term=t('a'))
    with pytest.raises(FOLProofError):
        check(bad, 'exists x. P(x)')
    with pytest.raises(FOLProofError):
        check(n('P(a)', 'forall_elim', p, term=t('a')), 'exists x. P(x)')
    with pytest.raises(FOLProofError):
        check(n('exists x. P(x)', 'exists_intro', n('Q(a)'), term=t('a')), 'Q(a)')


def test_equality_rules():
    a = n('a=b')
    b = n('b=c')
    assert check(n('a=c', 'eq_trans', a, b), 'a=b', 'b=c') == 3
    assert check(n('b=a', 'eq_sym', a), 'a=b') == 2
    assert check(n('f(a)=f(a)', 'eq_refl')) == 1
    proof = n('P(f(b))', 'eq_subst', a, n('P(f(a))'),
              template=f('P(f(?z))'), variable=Var('z'))
    assert check(proof, 'a=b', 'P(f(a))') == 3
    bad = n('Q(b)', 'eq_subst', a, n('P(a)'), template=f('P(?z)'), variable=Var('z'))
    with pytest.raises(FOLProofError):
        check(bad, 'a=b', 'P(a)')


@pytest.mark.parametrize('proof', [
    n('P(a)'), n('a=b', 'eq_refl'), n('P(a)', 'magic'),
    n('P(a)', 'imp_intro', n('P(a)')), n('P(a)', 'hyp', n('P(a)')),
    n('P(a)', 'hyp', term=t('a')), n('P(a)', 'forall_elim', n('P(a)')),
    n('P(a) -> Q(a)', 'imp_intro', n('Q(a)')),
])
def test_invalid_proof(proof):
    with pytest.raises(FOLProofError):
        check(proof)


def test_signature_and_expected_goal():
    proof = n('P(a)')
    with pytest.raises(FOLProofError, match='arity'):
        check(proof, 'P(a)', 'P(a,b)')
    with pytest.raises(FOLProofError, match='Unexpected goal'):
        verify(proof, (f('P(a)'),), f('Q(a)'))
    with pytest.raises(FOLProofError, match='resource limit'):
        verify(proof, (f('P(a)'),), proof.formula, max_nodes=0)


@pytest.mark.parametrize(('proof', 'premises'), [
    (n('true', 'true_intro'), ()),
    (n('P(a) & Q(a)', 'and_intro', n('P(a)'), n('Q(a)')), ('P(a)', 'Q(a)')),
    (n('P(a)', 'and_left', n('P(a) & Q(a)')), ('P(a) & Q(a)',)),
    (n('Q(a)', 'and_right', n('P(a) & Q(a)')), ('P(a) & Q(a)',)),
    (n('P(a) | Q(a)', 'or_left', n('P(a)')), ('P(a)',)),
    (n('P(a) | Q(a)', 'or_right', n('Q(a)')), ('Q(a)',)),
    (n('Q(a)', 'false_elim', n('false')), ('false',)),
    (n('P(a)', 'dne', n('!!P(a)')), ('!!P(a)',)),
    (n('false', 'not_elim', n('!P(a)'), n('P(a)')), ('!P(a)', 'P(a)')),
    (n('!P(a)', 'not_intro', n('false', 'not_elim', n('!P(a)'), n('P(a)'))), ('!P(a)',)),
    (n('P(a) -> Q(a)', 'iff_left', n('P(a) <-> Q(a)')), ('P(a) <-> Q(a)',)),
    (n('Q(a) -> P(a)', 'iff_right', n('P(a) <-> Q(a)')), ('P(a) <-> Q(a)',)),
    (n('P(a) <-> Q(a)', 'iff_intro', n('P(a) -> Q(a)'), n('Q(a) -> P(a)')),
     ('P(a) -> Q(a)', 'Q(a) -> P(a)')),
    (n('R(a)', 'or_elim', n('P(a) | Q(a)'),
       n('R(a)', 'imp_elim', n('P(a) -> R(a)'), n('P(a)')),
       n('R(a)', 'imp_elim', n('Q(a) -> R(a)'), n('Q(a)'))),
     ('P(a) | Q(a)', 'P(a) -> R(a)', 'Q(a) -> R(a)')),
])
def test_propositional_rules(proof, premises):
    assert check(proof, *premises) >= 1
