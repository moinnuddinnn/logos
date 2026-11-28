import subprocess
import sys

import pytest

from logos.cli import main


def test_evaluate_cli(capsys):
    assert main(["evaluate", "(P & (P -> Q)) -> Q"]) == 0
    out = capsys.readouterr().out
    assert "Classification: TAUTOLOGY" in out
    assert "Valuations examined: 4" in out
    assert "Valid: True" in out
    assert "Countermodel: (none)" in out


def test_contingent_cli(capsys):
    assert main(["evaluate", "P -> Q"]) == 0
    out = capsys.readouterr().out
    assert "Classification: CONTINGENT" in out
    assert "Countermodel: P=T, Q=F" in out
    assert "Satisfiable: True" in out


def test_truth_table_cli(capsys):
    assert main(["truth-table", "P -> Q"]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "P | Q | Result", "F | F | T", "F | T | T", "T | F | F", "T | T | T",
    ]


def test_truth_table_constants(capsys):
    assert main(["truth-table", "false"]) == 0
    assert capsys.readouterr().out == "Result\nF\n"


def test_entailment_cli(capsys):
    assert main(["entails", "Q", "--premise", "P", "--premise", "P -> Q"]) == 0
    assert "Entailed: True" in capsys.readouterr().out
    assert main(["entails", "P", "--premise", "Q", "--premise", "P -> Q"]) == 0
    assert "Countermodel: P=F, Q=T" in capsys.readouterr().out
    assert main(["entails", "false"]) == 0
    assert "Countermodel: {}" in capsys.readouterr().out


@pytest.mark.parametrize("args", [
    ["evaluate", "P @ Q"], ["evaluate", "P ->"],
    ["truth-table", "P & Q", "--max-atoms", "1"],
    ["entails", "P", "--premise", "Q ->"],
])
def test_semantic_cli_errors(args, capsys):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
    assert capsys.readouterr().err.startswith("logos: error:")


def test_module_entry_point():
    result = subprocess.run(
        [sys.executable, "-m", "logos", "evaluate", "P | !P"],
        capture_output=True, text=True, check=True,
    )
    assert "Classification: TAUTOLOGY" in result.stdout
