import json

import pytest

from logos.cli import main
from logos.neural.rl_policy import ActorCritic


def test_rl_prove_and_verify(tmp_path, capsys):
    model = tmp_path / 'model.npz'
    cert = tmp_path / 'cert.json'
    ActorCritic(4).save(model)
    assert main(['rl-prove', 'P -> P', '--model', str(model), '--certificate', str(cert)]) == 0
    assert 'Independently verified: True' in capsys.readouterr().out
    assert main(['verify', str(cert), '--goal', 'P -> P', '--theorem']) == 0
    assert main(['rl-prove', 'P -> Q', '--model', str(model)]) == 1
    assert main(['rl-prove', 'P -> P', '--model', str(model), '--max-depth', '0']) == 3
    assert main(['rl-prove', 'P -> P', '--model', str(model), '--strategy', 'puct']) == 0


def test_rl_training_and_evaluation(tmp_path, capsys):
    data = tmp_path / 'data'
    model = tmp_path / 'run'
    assert main(['dataset-generate', '--count', '30', '--output', str(data)]) == 0
    capsys.readouterr()
    assert main(['rl-train', str(data), '--output', str(model), '--episodes', '4',
                 '--hidden', '4']) == 0
    assert (model / 'model.npz').exists()
    assert len(json.loads((model / 'history.json').read_text())['history']) == 4
    capsys.readouterr()
    args = [str(data), '--model', str(model / 'model.npz'), '--count', '2']
    assert main(['rl-evaluate', *args]) == 0
    assert json.loads(capsys.readouterr().out)['problems'] > 0
    assert main(['rl-benchmark', *args, '--simulations', '4']) == 0
    assert 'neural-puct' in json.loads(capsys.readouterr().out)['summary']
    with pytest.raises(SystemExit) as exc:
        main(['rl-train', str(data), '--output', str(model)])
    assert exc.value.code == 2
