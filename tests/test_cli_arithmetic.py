import pytest

from logos.cli import main


def test_cli_axioms(capsys):
    assert main(['pa-axioms']) == 0
    assert 'enabled' in capsys.readouterr().out
    assert main(['pa-axioms', '--theory', 'recursive']) == 0
    assert 'disabled' in capsys.readouterr().out


def test_cli_prove(tmp_path, capsys):
    path = str(tmp_path / 'proof.json')
    goal = 'forall x. add(zero,x)=x'
    assert main(['pa-prove', goal, '--show-proof', '--certificate', path]) == 0
    assert 'Independently verified: True' in capsys.readouterr().out
    assert main(['pa-verify', path, '--goal', goal]) == 0
    assert 'Verified: True' in capsys.readouterr().out
    with pytest.raises(SystemExit) as exc:
        main(['pa-verify', path, '--theory', 'recursive'])
    assert exc.value.code == 2


def test_cli_normalize(capsys):
    assert main(['pa-normalize', 'add(succ(zero),succ(zero))']) == 0
    assert 'Normal form: succ(succ(zero))' in capsys.readouterr().out
    assert main(['pa-normalize', 'add(zero,zero)', '--max-work', '1']) == 3
    assert main(['pa-prove', 'zero=succ(zero)']) == 3
