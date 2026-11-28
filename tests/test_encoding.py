from dataclasses import replace

import pytest

from logos.neural.encoding import (
    FEATURE_NAMES,
    LABELS,
    TOKEN_IDS,
    TOKENS,
    EncodingError,
    State,
    batches,
    collate,
    encode,
    encode_example,
    state_from_example,
)
from logos.parser.parser import parse


def state(goal, *context, blocks=(), depth=0):
    return State(parse(goal), tuple(map(parse, context)),
                 tuple((parse(a), parse(b)) for a, b in blocks), depth)


def names(row):
    return [TOKENS[i] for i in row.input_ids]


def test_prefix():
    assert names(encode(state('P -> Q', 'P'))) == [
        'BOS', 'GOAL', 'IMPLIES', 'ATOM_0', 'ATOM_1', 'END',
        'CONTEXT', 'ATOM_0', 'END', 'EOS',
    ]


def test_postfix():
    assert names(encode(state('!(P & Q)'), order='postfix')) == [
        'BOS', 'GOAL', 'ATOM_0', 'ATOM_1', 'AND', 'NOT', 'END', 'EOS',
    ]


def test_alpha_renaming_and_shared_atoms():
    a = encode(state('P -> Q', 'Q & P', blocks=(('P', 'Q'),)))
    b = encode(state('X -> Y', 'Y & X', blocks=(('X', 'Y'),)))
    c = encode(state('X -> Y', 'X & Y', blocks=(('X', 'Y'),)))
    assert a == b
    assert a.input_ids != c.input_ids


@pytest.mark.parametrize('formula, token', [('true', 'TRUE'), ('false', 'FALSE'),
                                            ('P | Q', 'OR'), ('P <-> Q', 'IFF')])
def test_operators(formula, token):
    assert token in names(encode(state(formula)))


def test_features_and_segments():
    row = encode(state('P & P', 'P & P', 'Q', blocks=(('P', 'P & P'),), depth=2))
    f = dict(zip(FEATURE_NAMES, row.features))
    assert f['goal.nodes'] == 3
    assert f['goal.max_depth'] == 2
    assert f['goal.distinct_atoms'] == 1
    assert f['goal.ATOM_0'] == 2
    assert f['context.formulas'] == 2
    assert f['context.distinct_atoms'] == 2
    assert f['scope_depth'] == 2
    assert f['closed_blocks'] == 1
    assert f['context_goal_matches'] == f['block_result_goal_matches'] == 1
    assert set(row.segment_ids) == set(range(5))
    assert row.segment_ids[0] == row.segment_ids[-1] == 0
    assert len(row.features) == len(FEATURE_NAMES) == 304


@pytest.mark.parametrize('label', LABELS)
def test_labels(label):
    assert encode(state('P'), label=label).label == LABELS.index(label)


def example():
    return {'goal': 'Q', 'scope': [1], 'context': [{'line': 1, 'formula': 'P'}],
            'closed_blocks': [{'hypothesis': 'P', 'result': 'Q'}],
            'label': 'imp_elim', 'refs': [3, 4], 'blocks': [2], 'line': 10}


def test_supervision_excluded():
    a = example()
    b = {**a, 'label': 'reit', 'refs': [100], 'blocks': [], 'line': 200}
    b['context'] = [{'line': 999, 'formula': 'P'}]
    assert state_from_example(a) == state_from_example(b)
    x, y = encode_example(a), encode_example(b)
    assert x.label != y.label
    assert replace(x, label=None) == replace(y, label=None)


@pytest.mark.parametrize('kwargs', [{'order': 'bad'}, {'max_tokens': 4}, {'max_tokens': True},
                                    {'max_tokens': 65537}, {'label': 'unknown'}])
def test_bad_config(kwargs):
    with pytest.raises(EncodingError):
        encode(state('P'), **kwargs)


def test_limits():
    assert len(encode(state('P'), max_tokens=5).input_ids) == 5
    with pytest.raises(EncodingError, match='budget'):
        encode(state('P', 'Q'), max_tokens=5)
    with pytest.raises(EncodingError, match='64 distinct'):
        encode(state(' | '.join(f'P{i}' for i in range(65))))
    with pytest.raises(EncodingError, match='scope'):
        encode(state('P', depth=-1))
    with pytest.raises(EncodingError, match='Invalid formula'):
        encode(State('bad'))


@pytest.mark.parametrize('bad', [{}, {'label': None}, {'label': 'reit', 'goal': 'P @ Q'}])
def test_bad_example(bad):
    with pytest.raises(EncodingError):
        encode_example(bad)


def test_collation():
    x, y = encode(state('P'), label='reit'), encode(state('P -> Q'))
    b = collate([x, y], pad_to=10)
    assert b.input_ids[0] == x.input_ids + (0,) * 5
    assert b.segment_ids[0][-1] == TOKEN_IDS['PAD'] == 0
    assert b.attention_mask[0] == (1,) * 5 + (0,) * 5
    assert b.features == (x.features, y.features)
    assert b.labels == (x.label, None)
    assert len(collate([x, y]).input_ids[0]) == len(y.input_ids)


def test_bad_batch():
    x = encode(state('P'))
    for rows, width in [([], None), ([x], 2), ([replace(x, features=())], None)]:
        with pytest.raises(EncodingError):
            collate(rows, pad_to=width)
    with pytest.raises(EncodingError):
        list(batches([x], 0))


def test_batch_remainder():
    x = encode(state('P'))
    assert [len(b.labels) for b in batches(iter([x] * 5), 2)] == [2, 2, 1]
    assert list(batches([], 2)) == []
