import json

import pytest

np = pytest.importorskip('numpy')

from logos.cli import main
from logos.neural.encoding import FEATURE_NAMES, LABELS
from logos.neural.mlp import MLP
from logos.neural.search_policy import NeuralPolicy
from logos.parser import parse
from logos.proof.deduction import Rule
from logos.search.actions import Action, SearchState
from logos.training.ann import save_model
from logos.verification.certificate import load_certificate
from logos.verification.kernel import verify


@pytest.fixture
def checkpoint(tmp_path):
    width = len(FEATURE_NAMES)
    model = MLP((width, len(LABELS)))
    model.params[0][:] = 0
    model.params[1][:] = np.arange(len(LABELS))
    path = tmp_path / 'model.npz'
    save_model(path, model, np.zeros(width), np.ones(width), 0)
    return path


def test_policy_scores_and_fallback(checkpoint):
    policy = NeuralPolicy(checkpoint)
    goal = parse('P | Q')
    actions = (Action(Rule.OR_LEFT, (parse('P'),)), Action(Rule.OR_RIGHT, (parse('Q'),)))
    scores = policy(SearchState(goal, (), 0, 1), actions)
    assert scores[0] < scores[1]
    oversized = tuple(parse(f'X{i}') for i in range(70))
    assert policy(SearchState(goal, oversized, 0, 1), actions) == (0., 0.)
    assert policy.calls == 2 and policy.fallbacks == 1


def test_guided_cli(checkpoint, tmp_path, capsys):
    proof, trace = tmp_path / 'proof.json', tmp_path / 'trace.json'
    args = ['prove', 'P | !P', '--model', str(checkpoint), '--trace', str(trace),
            '--certificate', str(proof)]
    assert main(args) == 0
    assert 'Guidance: neural' in capsys.readouterr().out
    verify(load_certificate(proof), expected_goal=parse('P | !P'), expected_premises=())
    doc = json.loads(trace.read_text())
    assert doc['status'] == 'PROVED' and doc['decisions']
    assert any(row['scores'] is not None for row in doc['decisions'])
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2  # Do not overwrite traces.


def test_benchmark_cli(checkpoint, tmp_path, capsys):
    raw = tmp_path / 'raw'
    assert main(['dataset-generate', '--count', '30', '--output', str(raw)]) == 0
    capsys.readouterr()
    args = ['search-benchmark', str(raw), '--model', str(checkpoint), '--count', '2']
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['problems'] == len(report['rows']) == 2
    assert report['summary']['paired']['both_proved'] == 2
    assert all(r['neural']['work'] <= report['limits']['max_states'] for r in report['rows'])
    with pytest.raises(SystemExit) as exc:
        main([*args, '--count', '0'])
    assert exc.value.code == 2
