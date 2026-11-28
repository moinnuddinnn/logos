import pytest

from logos.cli import main


def test_equivalence_cli(capsys):
    assert main(["equivalent", "P -> Q", "!P | Q"]) == 0
    assert "Equivalent: True" in capsys.readouterr().out
    assert main(["equivalent", "P -> Q", "Q -> P"]) == 0
    assert "Countermodel: P=F, Q=T" in capsys.readouterr().out


@pytest.mark.parametrize("args, expected", [
    (["normalize", "!(P | Q)", "--form", "nnf"], "(¬P ∧ ¬Q)"),
    (["normalize", "P | (Q & R)", "--form", "cnf", "--ascii"], "((P | Q) & (P | R))"),
    (["normalize", "P & (Q | R)", "--form", "dnf"], "((P ∧ Q) ∨ (P ∧ R))"),
    (["simplify", "P | !P"], "⊤"),
    (["eliminate", "P -> Q", "--ascii"], "(!P | Q)"),
])
def test_transform_cli(args, expected, capsys):
    assert main(args) == 0
    assert capsys.readouterr().out.strip() == expected


@pytest.mark.parametrize("args", [
    ["normalize", "P ->", "--form", "cnf"],
    ["normalize", "P & Q", "--form", "cnf", "--max-nodes", "1"],
    ["equivalent", "P", "Q", "--max-atoms", "1"],
    ["simplify", "P @ Q"],
    ["eliminate", "P <-> Q", "--max-nodes", "3"],
])
def test_cli_errors(args, capsys):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
    assert "logos: error:" in capsys.readouterr().err
