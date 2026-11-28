import pytest

from logos.cli import main
from logos.parser import parse
from logos.verification.certificate import load_certificate
from logos.verification.kernel import verify


def test_prove_export(tmp_path, capsys):
    path = tmp_path / "proof.json"
    assert main(["prove", "(P & Q) -> (Q & P)", "--certificate", str(path), "--ascii"]) == 0
    output = capsys.readouterr().out
    assert "Status: PROVED" in output and "Independently verified: True" in output
    verify(load_certificate(path), expected_goal=parse("(P & Q) -> (Q & P)"),
           expected_premises=())


def test_prove_argument(capsys):
    assert main(["prove", "Q", "--premise", "P", "--premise", "P -> Q"]) == 0
    assert "imp_elim" in capsys.readouterr().out


def test_countermodel_no_export(tmp_path, capsys):
    path = tmp_path / "proof.json"
    assert main(["prove", "P -> Q", "--certificate", str(path)]) == 1
    assert "Countermodel: P=T, Q=F" in capsys.readouterr().out
    assert not path.exists()


def test_unknown_no_export(tmp_path, capsys):
    path = tmp_path / "proof.json"
    assert main(["prove", "P -> P", "--max-depth", "0", "--certificate", str(path)]) == 3
    assert "Status: UNKNOWN" in capsys.readouterr().out
    assert not path.exists()


@pytest.mark.parametrize("args", [["P ->"], ["P @ Q"], ["P", "--max-states", "0"]])
def test_invalid_input(args, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["prove", *args])
    assert exc.value.code == 2
    assert "logos: error:" in capsys.readouterr().err
