import pytest

from logos.cli import main


def test_parse_cli(capsys):
    assert main(["parse", "P -> Q", "--tree", "--atoms", "--ascii"]) == 0
    assert capsys.readouterr().out == "(P -> Q)\nIMPLIES\n  ATOM P\n  ATOM Q\nAtoms: P, Q\n"


def test_parse_constants(capsys):
    assert main(["parse", "true", "--atoms"]) == 0
    assert capsys.readouterr().out == "⊤\nAtoms: (none)\n"


@pytest.mark.parametrize("source", ["P ->", "P @ Q"])
def test_parse_error(source, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["parse", source])
    assert exc.value.code == 2
    assert "offset" in capsys.readouterr().err


def test_help_default(capsys):
    assert main([]) == 0
    assert "parse" in capsys.readouterr().out
