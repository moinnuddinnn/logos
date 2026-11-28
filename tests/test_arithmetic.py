import pytest

from logos.arithmetic import certificate
from logos.arithmetic.prover import normalize, prove
from logos.arithmetic.theory import (
    AXIOMS,
    base_axioms,
    induction_instance,
    is_induction,
    validate_formula,
    validate_premises,
)
from logos.logic.first_order import FOLError
from logos.parser.first_order import parse_formula as f
from logos.parser.first_order import parse_term as t
from logos.verification.fol_certificate import save as fol_save
from logos.verification.fol_kernel import ProofNode, verify


@pytest.mark.parametrize('text', [
    'add(succ(zero),succ(zero))=succ(succ(zero))',
    'forall x. add(x,zero)=x',
    'forall x. add(zero,x)=x',
    'forall x. forall y. add(succ(x),y)=succ(add(x,y))',
    'forall x. forall y. add(x,y)=add(y,x)',
    'forall x. forall y. forall z. add(add(x,y),z)=add(x,add(y,z))',
    'forall x. mul(zero,x)=zero',
    'forall x. mul(x,succ(zero))=x',
    'forall x. !(succ(x)=zero)',
    'forall x. forall y. (succ(x)=succ(y) -> x=y)',
    'forall x. x=x',
    'mul(succ(succ(zero)),succ(succ(zero)))=succ(succ(succ(succ(zero))))',
])
def test_proof(text):
    goal = f(text)
    result = prove(goal)
    assert result.proof is not None
    validate_premises(result.premises, 'pa')
    assert verify(result.proof, result.premises, goal) > 0


@pytest.mark.parametrize('text', ['zero=succ(zero)', 'forall x. x=zero', 'false'])
def test_unknown(text):
    assert prove(f(text)).proof is None


@pytest.mark.parametrize('text', ['P(zero)', '?x=zero', 'succ(zero,zero)=zero', 'a=zero'])
def test_signature(text):
    with pytest.raises(FOLError):
        validate_formula(f(text))


def test_theory_selection():
    assert len(base_axioms('pa')) == 6
    assert len(base_axioms('recursive')) == 4
    with pytest.raises(FOLError):
        base_axioms('other')
    assert prove(f('forall x. add(x,zero)=x'), theory='recursive').proof
    assert prove(f('forall x. add(zero,x)=x'), theory='recursive').proof is None
    with pytest.raises(FOLError):
        validate_premises((AXIOMS[0],), 'recursive')


def test_induction():
    schema = induction_instance(f('forall x. add(zero,x)=x'))
    assert is_induction(schema)
    validate_premises((schema,), 'pa')
    with pytest.raises(FOLError):
        validate_premises((schema,), 'recursive')
    assert not is_induction(f('true -> forall x. x=zero'))
    assert not is_induction(f('true'))
    with pytest.raises(FOLError):
        induction_instance(f('exists x. x=x'))


def test_parameterized_induction():
    schema = f('forall y. ((add(y,zero)=y & forall x. (add(y,x)=y -> add(y,succ(x))=y)) -> forall x. add(y,x)=y)')
    assert is_induction(schema)
    validate_premises((schema,), 'pa')
    # The schema is valid, but not its conclusion without proving base and step.
    with pytest.raises(FOLError):
        validate_premises((f('forall y. forall x. add(y,x)=y'),), 'pa')


def test_normalization():
    result = normalize(t('mul(succ(succ(zero)),succ(succ(zero)))'))
    assert result.proof.formula.right == t('succ(succ(succ(succ(zero))))')
    assert verify(result.proof, result.premises, result.proof.formula)
    assert normalize(t('zero')).proof.formula == f('zero=zero')


def test_budgets():
    assert prove(f('forall x. add(zero,x)=x'), max_work=1).proof is None
    assert normalize(t('add(zero,zero)'), max_work=1).proof is None
    for fn, arg in ((prove, f('zero=zero')), (normalize, t('zero'))):
        with pytest.raises(FOLError):
            fn(arg, max_work=0)


def test_certificate(tmp_path):
    goal = f('forall x. forall y. add(x,y)=add(y,x)')
    result = prove(goal)
    path = tmp_path / 'proof.json'
    certificate.save(path, result.proof, result.premises, goal)
    assert certificate.load(path, expected_goal=f('forall a. forall b. add(a,b)=add(b,a)'))[3]
    with pytest.raises(FOLError):
        certificate.load(path, theory='recursive')
    with pytest.raises(FOLError):
        certificate.load(path, expected_goal=f('zero=zero'))


def test_reject_arbitrary_axiom(tmp_path):
    goal = f('zero=succ(zero)')
    proof = ProofNode(goal, 'hyp')
    path = tmp_path / 'forged.json'
    fol_save(path, proof, (goal,), goal)  # a valid sequent, not a PA theorem
    with pytest.raises(FOLError, match='outside'):
        certificate.load(path)
    with pytest.raises(FOLError):
        certificate.save(tmp_path / 'bad.json', proof, (goal,), goal)
