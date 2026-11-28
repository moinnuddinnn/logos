import pytest

from logos.cli import main


def test_dataset_cli(tmp_path, capsys):
    path = str(tmp_path / "data")
    assert main(["dataset-generate", "--count", "20", "--output", path]) == 0
    assert "Problems: 20" in capsys.readouterr().out
    assert main(["dataset-check", path]) == 0
    assert "Dataset verified: True" in capsys.readouterr().out


@pytest.mark.parametrize("command", [["dataset-generate", "--count", "0", "--output", "unused"],
                                     ["dataset-check", "nonexistent"]])
def test_dataset_cli_error(command, capsys):
    with pytest.raises(SystemExit) as exc:
        main(command)
    assert exc.value.code == 2
    assert "logos: error:" in capsys.readouterr().err
