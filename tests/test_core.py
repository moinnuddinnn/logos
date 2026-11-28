import pytest

from logos.cli import main


def test_info(capsys):
    assert main(["info"]) == 0
    assert "LOGOS 0.1.0" in capsys.readouterr().out


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert "LOGOS 0.1.0" in capsys.readouterr().out


def test_tokenize(capsys):
    assert main(["tokenize", "P -> Q"]) == 0
    assert "IMPLIES" in capsys.readouterr().out


def test_invalid_formula(capsys):
    with pytest.raises(SystemExit) as exc:
        main(["tokenize", "P @ Q"])
    assert exc.value.code == 2
    assert "offset 2" in capsys.readouterr().err
