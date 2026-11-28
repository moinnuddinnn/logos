import json

import pytest

np = pytest.importorskip('numpy')

from logos.cli import main
from logos.neural.mlp import NeuralError
from logos.training.ann import fit, load_data, load_model, metrics, save_model


@pytest.fixture(scope='module')
def encoded(tmp_path_factory):
    root = tmp_path_factory.mktemp('ann')
    raw, out = str(root / 'source'), str(root / 'encoded')
    assert main(['dataset-generate', '--count', '30', '--output', raw]) == 0
    assert main(['dataset-encode', raw, '--output', out]) == 0
    return root / 'encoded'


def test_train_and_reload(encoded, tmp_path):
    data = load_data(encoded)
    model, mean, scale, majority, report = fit(data, hidden=(12,), epochs=3)
    np.testing.assert_allclose(mean, data['train'][0].mean(axis=0))
    assert 1 <= report['best_epoch'] <= 3
    path = tmp_path / 'model.npz'
    save_model(path, model, mean, scale, majority)
    loaded, mu, sigma, base = load_model(path)
    x, y = data['test']
    np.testing.assert_allclose(model.predict_proba((x-mean)/scale),
                               loaded.predict_proba((x-mu)/sigma))
    assert base == majority
    result = metrics(loaded, (x-mu)/sigma, y, base)
    assert 0 <= result['accuracy'] <= result['top3_accuracy'] <= 1
    assert sum(map(sum, result['confusion_matrix'])) == len(y)
    with pytest.raises(FileExistsError):
        save_model(path, model, mean, scale, majority)


def test_reproducibility(encoded):
    data = load_data(encoded)
    a = fit(data, hidden=(8,), epochs=2)
    b = fit(data, hidden=(8,), epochs=2)
    for p, q in zip(a[0].params, b[0].params):
        np.testing.assert_array_equal(p, q)
    assert a[-1] == b[-1]


def test_test_split_not_used(encoded):
    data = load_data(encoded)
    a = fit(data, hidden=(8,), epochs=2)
    b = fit({k: v for k, v in data.items() if k != 'test'}, hidden=(8,), epochs=2)
    assert a[-1] == b[-1]


def test_corrupt_data(encoded, tmp_path):
    import shutil

    path = tmp_path / 'copy'
    shutil.copytree(encoded, path)
    with (path / 'train.jsonl').open('a') as stream:
        stream.write('{}\n')
    with pytest.raises(NeuralError, match='checksum'):
        load_data(path)


def test_cli(encoded, tmp_path, capsys):
    assert main(['ann-check']) == 0
    assert 'Gradient check passed' in capsys.readouterr().out
    output = tmp_path / 'run'
    assert main(['ann-train', str(encoded), '--output', str(output), '--hidden', '8',
                 '--epochs', '2']) == 0
    assert 'Checkpoint saved' in capsys.readouterr().out
    assert main(['ann-evaluate', str(encoded), '--model', str(output / 'model.npz')]) == 0
    report = json.loads(capsys.readouterr().out)
    assert 0 <= report['accuracy'] <= 1
    with pytest.raises(SystemExit) as exc:
        main(['ann-train', str(encoded), '--output', str(output)])
    assert exc.value.code == 2


def test_bad_checkpoint(tmp_path):
    path = tmp_path / 'bad.npz'
    np.savez(path, metadata='{}')
    with pytest.raises(NeuralError):
        load_model(path)
