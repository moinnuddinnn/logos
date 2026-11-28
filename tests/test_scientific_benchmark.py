import json

import pytest

from logos.benchmark.cache import CachedPolicy
from logos.benchmark.runner import benchmark
from logos.benchmark.suite import generate_suite, load_suite
from logos.cli import main
from logos.datasets import generate, write_dataset
from logos.parser import parse
from logos.proof.deduction import Rule
from logos.search.actions import Action, SearchState


def uniform(state, actions):
    return tuple(1.0 for _ in actions)


def test_cache_exact_state_and_eviction():
    cache = CachedPolicy(uniform, 1)
    p = parse('P')
    state = SearchState(p, (), 0, 1)
    other = SearchState(p, (), 0, 2)
    actions = (Action(Rule.AND_LEFT, (p,)),)
    assert cache(state, actions) == cache(state, actions) == (1.,)
    cache(other, actions)
    cache(state, actions)
    assert cache.statistics() == {'hits': 1, 'misses': 3, 'entries': 1, 'capacity': 1}
    cache(state, ())
    assert cache.statistics()['misses'] == 4


@pytest.mark.parametrize('capacity', [-1, 65537, True])
def test_bad_cache(capacity):
    with pytest.raises(ValueError):
        CachedPolicy(uniform, capacity)


def test_fresh_suite(tmp_path):
    doc = generate_suite(50, 2026)
    assert doc == generate_suite(50, 2026)
    assert doc != generate_suite(50, 2027)
    assert sum(t['valid'] for t in doc['tasks']) == 40
    assert len({t['group'] for t in doc['tasks']}) == 50
    path = tmp_path / 'suite.json'
    path.write_text(json.dumps(doc))
    tasks = load_suite(path)
    assert [t.document() for t in tasks] == doc['tasks']


@pytest.mark.parametrize('corruption', ['valid', 'group', 'duplicate', 'family', 'schema'])
def test_reject_corruption(tmp_path, corruption):
    doc = generate_suite(5)
    if corruption == 'duplicate':
        doc['tasks'].append(doc['tasks'][0])
    elif corruption == 'schema':
        doc['schema'] = 'wrong'
    else:
        doc['tasks'][0][corruption] = False if corruption == 'valid' else 'wrong'
    path = tmp_path / 'suite.json'
    path.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        load_suite(path)


def test_dataset_exclusion(tmp_path):
    data, outcomes = generate(10)
    path = tmp_path / 'dataset'
    write_dataset(path, data, {'count': 10}, outcomes)
    doc = generate_suite(20, exclude=path)
    assert not ({r['group'] for r in data} & {t['group'] for t in doc['tasks']})
    assert doc['excluded_groups'] == len({r['group'] for r in data})


def test_comparison_and_ablation(tmp_path):
    path = tmp_path / 'suite.json'
    path.write_text(json.dumps(generate_suite(5)))
    report = benchmark(load_suite(path), ann=uniform, rl=uniform, seeds=(42, 43),
                       simulations=8, max_states=1000, memory=True)
    assert len(report['rows']) == 10
    assert len(report['summary']) == 11
    for stats in report['summary'].values():
        assert stats['countermodels'] == 2
        assert stats['valid_trials'] == 8
        assert stats['peak_python_bytes'] > 0
    for row in report['rows']:
        for mode in ('ann-dfs', 'ann-puct', 'rl-dfs', 'rl-puct'):
            a, b = row['results'][mode], row['results'][mode + '-cached']
            assert a['proof_sha256'] == b['proof_sha256']
            assert a['work'] == b['work']


def test_cli(tmp_path, capsys):
    suite, report = tmp_path / 'suite.json', tmp_path / 'report.json'
    assert main(['benchmark-generate', '--count', '5', '--output', str(suite)]) == 0
    assert main(['benchmark-run', str(suite), '--output', str(report), '--simulations', '4',
                 '--max-states', '500']) == 0
    assert len(json.loads(report.read_text())['sha256']['suite']) == 64
    assert 'Saved:' in capsys.readouterr().out
    with pytest.raises(SystemExit) as exc:
        main(['benchmark-generate', '--output', str(suite)])
    assert exc.value.code == 2


@pytest.mark.parametrize('seeds', [(), (42, 42), (-1,)])
def test_bad_seeds(seeds):
    with pytest.raises(ValueError):
        benchmark([object()], seeds=seeds)


def test_real_checkpoint_cli(tmp_path):
    import numpy as np

    from logos.neural.encoding import FEATURE_NAMES, LABELS
    from logos.neural.mlp import MLP
    from logos.neural.rl_policy import ActorCritic
    from logos.training.ann import save_model

    ann, rl = tmp_path / 'ann.npz', tmp_path / 'rl.npz'
    width = len(FEATURE_NAMES)
    save_model(ann, MLP((width, len(LABELS))), np.zeros(width), np.ones(width), 0)
    ActorCritic(4).save(rl)
    suite, report = tmp_path / 'suite.json', tmp_path / 'report.json'
    main(['benchmark-generate', '--count', '5', '--output', str(suite)])
    assert main(['benchmark-run', str(suite), '--output', str(report), '--simulations', '4',
                 '--max-states', '500', '--ann-model', str(ann), '--rl-model', str(rl)]) == 0
    doc = json.loads(report.read_text())
    assert len(doc['summary']) == 11
    assert set(doc['sha256']) == {'suite', 'ann', 'rl'}
