import json

import pytest

from logos.cli import main
from logos.proof import ProofError
from logos.proof.script import run_script


def test_cli_rules(capsys):
    assert main(["rules"]) == 0
    assert len(capsys.readouterr().out.splitlines()) == 17


def test_cli_proof(capsys):
    assert main(["deduce", "examples/proofs/identity.json", "--ascii"]) == 0
    assert "Goal established: (P -> P)" in capsys.readouterr().out


@pytest.mark.parametrize("step", [1, {}, {"close": False}, {"rule": 1},
                                  {"assume": 1}, {"rule": "reit", "refs": 1},
                                  {"rule": "reit", "refs": [2]}, {"assume": "P ->"}])
def test_invalid_steps(step):
    with pytest.raises(ProofError, match="Step 1"):
        run_script({"premises": ["P"], "goal": "P", "steps": [step]})


@pytest.mark.parametrize("document", [[], {}, {"premises": [], "goal": 1, "steps": []},
                                      {"premises": "P", "goal": "P", "steps": []}])
def test_invalid_document(document):
    with pytest.raises(ProofError):
        run_script(document)


@pytest.mark.parametrize("contents", [None, "{", json.dumps({"premises": [], "goal": "P",
                                                              "steps": []})])
def test_cli_bad_script(tmp_path, capsys, contents):
    path = tmp_path / "proof.json"
    if contents is not None:
        path.write_text(contents)
    with pytest.raises(SystemExit) as exc:
        main(["deduce", str(path)])
    assert exc.value.code == 2
    assert "logos: error:" in capsys.readouterr().err
