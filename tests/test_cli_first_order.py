import pytest

from logos.cli import main


def test_inspect(capsys):
    assert main(["fol-parse", "forall x. R(f(x),?y)", "--tree", "--symbols"]) == 0
    text = capsys.readouterr().out
    assert "Free variables: y" in text
    assert "Bound variables: x" in text
    assert "FORALL x" in text
    assert '"functions": {"f": 1}' in text


def test_alpha(capsys):
    assert main(["fol-alpha", "forall x. P(x)", "forall y. P(y)"]) == 0
    assert "Alpha-equivalent: True" in capsys.readouterr().out


def test_substitution_and_instantiation(capsys):
    assert main(["fol-substitute", "forall y. R(?x,y)", "--var", "x", "--term", "?y",
                 "--ascii"]) == 0
    assert "(forall y_0. R(?y, y_0))" in capsys.readouterr().out
    assert main(["fol-instantiate", "forall x. P(x)", "--term", "a"]) == 0
    assert capsys.readouterr().out.strip() == "P(a)"


def test_bad_formula(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["fol-parse", "forall x P(x)"])
    assert exc.value.code == 2
    assert "offset" in capsys.readouterr().err
