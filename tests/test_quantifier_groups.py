import pytest

from logos.logic.first_order import FOLError, format_formula, free_variables
from logos.parser.first_order import MAX_DEPTH, parse_formula


@pytest.mark.parametrize(('source', 'canonical'), [
    ('forall x y. R(x,y)', 'forall x. forall y. R(x,y)'),
    ('∀ x y, R(x,y)', 'forall x. forall y. R(x,y)'),
    ('∃ x y, R(x,y)', 'exists x. exists y. R(x,y)'),
    ('exists x y z. R(x,y,z)', 'exists x. exists y. exists z. R(x,y,z)'),
    ('∀ x y, ∃ z, R(x,y,z)', 'forall x. forall y. exists z. R(x,y,z)'),
    ('(∀ x y, R(x,y)) -> P(?x)', '(forall x. forall y. R(x,y)) -> P(?x)'),
    ('∀ x y, P(x()) & Q(y)', 'forall x. forall y. P(x()) & Q(y)'),
    ('∀ x y, ∃ x, R(x,y)', 'forall x. forall y. exists x. R(x,y)'),
])
def test_group_expansion(source, canonical):
    node = parse_formula(source)
    assert node == parse_formula(canonical)
    assert parse_formula(format_formula(node, ascii=True)) == node
    assert parse_formula(format_formula(node)) == node


def test_group_scope():
    node = parse_formula('(∀ x y, R(x,y)) & P(?x,?z)')
    assert free_variables(node) == {'x', 'z'}
    assert free_variables(parse_formula('∀ x y, R(x,y) -> Q(x)')) == set()


@pytest.mark.parametrize('source', [
    'forall x P(x)',
    '∀ , P(x)',
    '∀ x x, P(x)',
    '∀ x y,',
    '∀ x, y, P(x,y)',
    '∀ x : Nat, P(x)',
    '∀ x y P(x,y)',
])
def test_invalid_group(source):
    with pytest.raises(FOLError):
        parse_formula(source)


def test_group_nesting_limit():
    names = ' '.join(f'x{i}' for i in range(MAX_DEPTH + 1))
    with pytest.raises(FOLError, match='nesting limit'):
        parse_formula(f'forall {names}, P')
