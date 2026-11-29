import pytest

from logos.logic.first_order import FOLError, format_formula, format_term, free_variables
from logos.parser.first_order import MAX_NUMERAL, parse_formula, parse_term


@pytest.mark.parametrize(('source', 'canonical'), [
    ('0', 'zero'),
    ('2', 'succ(succ(zero))'),
    ('a + b * c', 'add(a,mul(b,c))'),
    ('(a + b) × c', 'mul(add(a,b),c)'),
    ('a + b + c', 'add(add(a,b),c)'),
    ('a * b * c', 'mul(mul(a,b),c)'),
    ('a + (b + c)', 'add(a,add(b,c))'),
    ('f(1, a + b)', 'f(succ(zero),add(a,b))'),
])
def test_term_desugaring(source, canonical):
    term = parse_term(source)
    assert term == parse_term(canonical)
    assert parse_term(format_term(term)) == term


@pytest.mark.parametrize(('source', 'canonical'), [
    ('2 + 2 = 4', 'add(succ(succ(zero)),succ(succ(zero)))=succ(succ(succ(succ(zero))))'),
    ('∀ x y, x+y=y+x', 'forall x. forall y. add(x,y)=add(y,x)'),
    ('∀ x y z, (x+y)*z=x*z+y*z',
     'forall x. forall y. forall z. mul(add(x,y),z)=add(mul(x,z),mul(y,z))'),
    ('(a + b) = c', 'add(a,b)=c'),
    ('((a + b)) = c', 'add(a,b)=c'),
    ('(P(a+b) & Q(0)) -> R(2)', 'P(add(a,b)) & Q(zero) -> R(succ(succ(zero)))'),
    ('¬(a+b=c)', '!add(a,b)=c'),
    ('∀ zero, zero=0', 'forall zero. zero=zero()'),
    ('∀ add, add+0=add', 'forall add. add(add,zero)=add'),
])
def test_formula_desugaring(source, canonical):
    formula = parse_formula(source)
    assert formula == parse_formula(canonical)
    assert parse_formula(format_formula(formula, ascii=True)) == formula
    assert parse_formula(format_formula(formula)) == formula


def test_free_variable_binding():
    assert free_variables(parse_formula('∀ x, x+?y=0')) == {'y'}


@pytest.mark.parametrize('source', [
    '2', 'a+b', '(a+b)', 'P(a)+b', '(P & Q)=a', '2x=2', '2(a)=2',
    '-1=0', '01=1', '1.5=1', '1/0=0', 'a+=b', 'a**b=c', 'a=b=c', 'P(1,)',
    'P(add) & a+b=c',
])
def test_invalid_arithmetic_formula(source):
    with pytest.raises(FOLError):
        parse_formula(source)


def test_arithmetic_limits():
    canonical = 'succ(' * MAX_NUMERAL + 'zero' + ')' * MAX_NUMERAL
    assert parse_term(str(MAX_NUMERAL)) == parse_term(canonical)

    for source in (str(MAX_NUMERAL + 1), '9' * 5000):
        with pytest.raises(FOLError, match='Numeral limit'):
            parse_term(source)

    with pytest.raises(FOLError, match='depth limit'):
        parse_term('+'.join(['a'] * 80))

    with pytest.raises(FOLError, match='size limit'):
        parse_formula('P(' + ','.join(['60'] * 80) + ')')

    with pytest.raises(FOLError, match='nesting limit'):
        parse_term('(' * 80 + 'a' + ')' * 80)
