import pytest

np = pytest.importorskip('numpy')

from logos.neural.mlp import MLP, NeuralError, gradient_check, softmax
from logos.neural.optim import Optimizer


def test_default_dimensions():
    model = MLP((304, 256, 128, 64, 17))
    assert model.parameter_count == 120337
    p = model.predict_proba(np.ones((2, 304)))
    assert p.shape == (2, 17)
    np.testing.assert_allclose(p.sum(axis=1), 1)


def test_stable_softmax():
    p = softmax(np.array([[10000., 10001.], [-10000., -10001.]]))
    assert np.isfinite(p).all()
    np.testing.assert_allclose(p.sum(axis=1), 1)


@pytest.mark.parametrize('widths', [(4, 3), (4, 5, 3), (4, 6, 5, 3)])
def test_gradients(widths):
    model = MLP(widths, 17)
    x = np.random.default_rng(19).normal(size=(7, 4))
    y = np.array([0, 1, 2, 1, 0, 2, 1])
    before = [p.copy() for p in model.params]
    assert gradient_check(model, x, y, samples=1000) < 1e-6
    for a, b in zip(before, model.params):
        np.testing.assert_array_equal(a, b)


@pytest.mark.parametrize('name', ['adam', 'sgd'])
def test_learns(name):
    model = MLP((2, 8, 2))
    opt = Optimizer(model.params, name=name, lr=.05)
    x = np.array([[0., 0.], [0., 1.], [1., 0.], [1., 1.]])
    y = np.array([0, 0, 1, 1])
    first = model.loss(x, y)
    for _ in range(200):
        _, grads = model.loss(x, y, gradients=True)
        opt.step(model.params, grads)
    assert model.loss(x, y) < first / 2
    assert np.array_equal(model.predict_proba(x).argmax(axis=1), y)


def test_adam_first_update():
    p = np.array([1., 2.])
    opt = Optimizer([p], lr=.01)
    opt.step([p], [np.array([2., -3.])])
    np.testing.assert_allclose(p, [.99, 2.01])


@pytest.mark.parametrize('widths', [(), (0, 3), (2, 1), (4096, 4096)])
def test_invalid_widths(widths):
    with pytest.raises(NeuralError):
        MLP(widths)


def test_bad_input():
    model = MLP((2, 3))
    with pytest.raises(NeuralError):
        model.loss([[1, 2]], [3])
    with pytest.raises(NeuralError):
        model.predict_proba([[np.nan, 0]])
    with pytest.raises(NeuralError):
        model.predict_proba([[1]])


def test_bad_optimizer():
    with pytest.raises(NeuralError):
        Optimizer([], lr=0)
    with pytest.raises(NeuralError):
        Optimizer([np.zeros(2)]).step([np.zeros(2)], [np.ones(3)])
