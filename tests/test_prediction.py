import json

import pytest

np = pytest.importorskip('numpy')

from logos.cli import main
from logos.neural.encoding import FEATURE_NAMES, LABELS, State
from logos.neural.mlp import MLP, NeuralError
from logos.neural.prediction import RulePredictor
from logos.parser.parser import parse
from logos.training.ann import save_model
from logos.training.prediction_report import calibration_error, per_rule, report


@pytest.fixture
def checkpoint(tmp_path):
    width = len(FEATURE_NAMES)
    model = MLP((width, len(LABELS)))
    model.params[0][:] = 0
    model.params[1][:] = np.arange(len(LABELS))
    path = tmp_path / 'model.npz'
    save_model(path, model, np.zeros(width), np.ones(width), 0)
    return path


def test_ranking_and_filter(checkpoint):
    predictor = RulePredictor(checkpoint)
    state = State(parse('Q'), (parse('P -> Q'), parse('P')))
    raw = predictor.predict(state, top_k=17)
    assert [r.rule for r in raw] == list(reversed(LABELS))
    assert sum(r.probability for r in raw) == pytest.approx(1)
    filtered = predictor.predict(state, applicable_only=True)
    assert len(filtered) == 1 and filtered[0].rule == 'imp_elim'
    assert filtered[0] == next(r for r in raw if r.rule == 'imp_elim')
    assert predictor.predict(State(parse('P')), applicable_only=True) == ()
    assert predictor.predict(state, top_k=1) == raw[:1]
    np.testing.assert_allclose(predictor.probabilities([state, state])[0],
                               predictor.probabilities([state])[0])


def test_bad_input(checkpoint):
    predictor = RulePredictor(checkpoint)
    with pytest.raises(NeuralError, match='empty'):
        predictor.probabilities([])
    for k in (0, 18, True):
        with pytest.raises(NeuralError, match='top_k'):
            predictor.predict(State(parse('P')), top_k=k)


def test_calibration_and_metrics():
    p = np.array([[1., 0.], [0., 1.]])
    assert calibration_error(p, np.array([0, 1])) == 0
    assert calibration_error(p, np.array([1, 0])) == 1
    cm = np.zeros((17, 17), dtype=int)
    cm[0, 0] = 2
    cm[0, 1] = 1
    cm[1, 0] = 1
    stats = per_rule(cm)
    assert stats[0]['f1'] == pytest.approx(2 / 3)
    assert stats[2]['precision'] == stats[2]['recall'] == 0


def test_report_and_cli(checkpoint, tmp_path, capsys):
    raw = tmp_path / 'raw'
    assert main(['dataset-generate', '--count', '30', '--output', str(raw)]) == 0
    capsys.readouterr()
    predictor = RulePredictor(checkpoint)
    for split in ('validation', 'test'):
        result = report(predictor, raw, split=split, batch_size=2)
        assert result['label_availability'] == 1
        assert result['empty_filtered'] == 0
        assert result['filtered_accuracy'] >= result['accuracy']
        assert result['filtered_top3_accuracy'] >= result['top3_accuracy']
        assert sum(r['support'] for r in result['per_rule']) == result['examples']
        assert 0 <= result['symbolic_first_accuracy'] <= 1
    assert main(['predict-rule', 'P -> P', '--block', 'P', 'P', '--model', str(checkpoint),
                 '--applicable-only']) == 0
    data = json.loads(capsys.readouterr().out)
    assert [r['rule'] for r in data['predictions']] == ['imp_intro']
    assert main(['ann-report', str(raw), '--model', str(checkpoint)]) == 0
    assert json.loads(capsys.readouterr().out)['label_availability'] == 1
    with pytest.raises(SystemExit) as exc:
        main(['predict-rule', 'P', '--model', str(checkpoint), '--top-k', '0'])
    assert exc.value.code == 2
    with pytest.raises(NeuralError, match='split'):
        report(predictor, raw, split='train')
    with pytest.raises(NeuralError, match='batch size'):
        report(predictor, raw, batch_size=0)
