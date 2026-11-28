import json

import pytest

from logos.cli import main
from logos.parser import parse
from logos.verification.certificate import load_certificate
from logos.verification.kernel import verify


def test_cli_certificate_and_stats(tmp_path, capsys):
    cert, stats = tmp_path / 'proof.json', tmp_path / 'stats.json'
    args = ['mcts-prove', 'P | !P', '--strategy', 'uct', '--certificate', str(cert),
            '--stats', str(stats)]
    assert main(args) == 0
    assert 'Independently verified: True' in capsys.readouterr().out
    verify(load_certificate(cert), expected_goal=parse('P | !P'), expected_premises=())
    report = json.loads(stats.read_text())
    assert report['simulations'] == 3 and report['status'] == 'PROVED'
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2


def test_cli_unknown_and_countermodel(tmp_path, capsys):
    path = tmp_path / 'no-proof.json'
    assert main(['mcts-prove', 'P -> Q', '--certificate', str(path)]) == 1
    assert 'Countermodel: P=T, Q=F' in capsys.readouterr().out
    assert main(['mcts-prove', 'P | !P', '--simulations', '1', '--certificate', str(path)]) == 3
    assert 'Status: UNKNOWN' in capsys.readouterr().out
    assert not path.exists()


def test_benchmark_and_neural_checkpoint(tmp_path, capsys):
    np = pytest.importorskip('numpy')
    from logos.neural.encoding import FEATURE_NAMES, LABELS
    from logos.neural.mlp import MLP
    from logos.training.ann import save_model

    width = len(FEATURE_NAMES)
    model = tmp_path / 'model.npz'
    save_model(model, MLP((width, len(LABELS))), np.zeros(width), np.ones(width), 0)
    assert main(['mcts-prove', 'P -> P', '--model', str(model)]) == 0
    assert 'neural: True' in capsys.readouterr().out
    raw = tmp_path / 'raw'
    assert main(['dataset-generate', '--count', '30', '--output', str(raw)]) == 0
    capsys.readouterr()
    args = ['mcts-benchmark', str(raw), '--model', str(model), '--count', '2']
    assert main(args) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['problems'] == 2
    assert set(report['summary']) == {'symbolic', 'uct', 'puct', 'neural-dfs', 'neural-puct'}
    with pytest.raises(SystemExit) as exc:
        main([*args, '--count', '0'])
    assert exc.value.code == 2
