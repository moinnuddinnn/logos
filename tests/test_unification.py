import pytest

from logos.logic.unification import UnificationError, apply, unify
from logos.parser.first_order import parse_term as t


@pytest.mark.parametrize(('left', 'right', 'expected'), [
    ('f(?x,a)', 'f(b,?y)', {'x': t('b'), 'y': t('a')}),
    ('a', 'a', {}),
    ('a', '?x', {'x': t('a')}),
    ('f(?x,?x)', 'f(?y,a)', {'x': t('a'), 'y': t('a')}),
    ('f(?x,?y)', 'f(g(?y),a)', {'x': t('g(a)'), 'y': t('a')}),
    ('?x', '?x', {}),
])
def test_unify(left, right, expected):
    a, b = t(left), t(right)
    result = unify(a, b)
    assert result == expected
    assert apply(a, result) == apply(b, result)
    assert all(apply(v, result) == v for v in result.values())


@pytest.mark.parametrize(('a', 'b'), [
    ('?x', 'f(?x)'), ('f(?x,?y)', 'f(g(?y),?x)'), ('a', 'b'),
    ('f(a)', 'g(a)'), ('f(a)', 'f(a,b)'), ('f(?x,?x)', 'f(a,b)'),
])
def test_no_unifier(a, b):
    with pytest.raises(UnificationError):
        unify(t(a), t(b))
