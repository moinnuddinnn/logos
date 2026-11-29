import copy

import pytest

from logos.logic.render import certificate_renderings, render_formula
from logos.parser import parse
from logos.parser.first_order import parse_formula


@pytest.mark.parametrize(('mode', 'source', 'expected'), [
    ('prop', '!(P & Q)', '¬(P ∧ Q)'),
    ('prop', '(P -> Q) -> R', '(P → Q) → R'),
    ('prop', 'P -> (Q -> R)', 'P → Q → R'),
    ('prop', 'P & (Q & R)', 'P ∧ (Q ∧ R)'),
    ('prop', '(P | Q) & R', '(P ∨ Q) ∧ R'),
    ('fol', '(forall x. P(x)) -> Q(?x)', '(∀ x, P(x)) → Q(?x)'),
    ('fol', 'forall x. exists x. P(x)', '∀ x, ∃ x, P(x)'),
    ('fol', 'forall x. P(x(),x)', '∀ x, P(x(), x)'),
    ('fol', 'forall x. add(x,zero)=x', '∀ x, add(x, zero) = x'),
    ('fol', 'forall x. x', '∀ x, x'),
    ('pa', '2+2=4', '2 + 2 = 4'),
    ('pa', 'forall x y, x+y=y+x', '∀ x, ∀ y, x + y = y + x'),
    ('pa', '(a+b)*c=d', '(a + b) × c = d'),
    ('pa', 'a+(b+c)=d', 'a + (b + c) = d'),
    ('pa', 'a*(b*c)=d', 'a × (b × c) = d'),
    ('pa', 'a+b*c=d', 'a + b × c = d'),
    ('pa', 'forall zero. zero=zero()', '∀ zero, zero = 0'),
    ('pa', 'forall add. add+0=add', '∀ add, add + 0 = add'),
    ('pa', '!(a+b=c)', '¬(a + b = c)'),
    ('mathlib', 'Prime(succ(succ(zero)))', 'Prime(2)'),
])
def test_unicode_round_trip(mode, source, expected):
    result = render_formula(source, mode)

    parser = parse if mode == 'prop' else parse_formula

    assert result['unicode'] == expected
    assert parser(result['unicode']) == parser(source)


def test_latex():
    assert render_formula('∀ x y, x*y=y*x', 'pa')['latex'] == (
        r'\forall x, \forall y, x \times y = y \times x'
    )

    assert render_formula('P_1 -> !Q_2', 'prop')['latex'] == (
        r'\mathrm{P\_1} \to \neg \mathrm{Q\_2}'
    )


def test_certificate_sidecar():
    certificate = {
        'proof': {
            'formula': 'add(zero,zero)=zero',
            'children': [
                {'formula': 'zero=zero', 'children': []},
                {'formula': 'invalid @', 'children': []},
            ],
        },
    }

    original = copy.deepcopy(certificate)

    assert certificate_renderings(certificate, 'pa') == {
        'add(zero,zero)=zero': '0 + 0 = 0',
        'zero=zero': '0 = 0',
    }

    assert certificate == original


def test_sidecar_limit():
    certificate = {
        'lines': [{'formula': f'P{i}'} for i in range(600)],
    }

    assert len(certificate_renderings(certificate, 'prop')) == 512
