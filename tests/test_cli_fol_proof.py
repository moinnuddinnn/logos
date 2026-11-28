import json

import pytest

from logos.cli import main
from logos.parser.first_order import parse_formula as f
from logos.verification.fol_certificate import load
from logos.verification.fol_kernel import FOLProofError


def test_cli_unify(capsys):
    assert main(['fol-unify', 'f(?x,a)', 'f(b,?y)']) == 0
    assert '"?x": "b"' in capsys.readouterr().out
    assert main(['fol-unify', '?x', 'f(?x)']) == 1
    assert 'Occurs check' in capsys.readouterr().out


def test_cli_proof(tmp_path, capsys):
    path = tmp_path / 'p.json'
    assert main(['fol-prove', 'forall x. x=x', '--certificate', str(path)]) == 0
    assert 'Independently verified: True' in capsys.readouterr().out
    assert main(['fol-verify', str(path), '--goal', 'forall y. y=y', '--theorem']) == 0
    assert 'Verified: True' in capsys.readouterr().out
    with pytest.raises(SystemExit) as exc:
        main(['fol-verify', str(path), '--goal', 'P(a)'])
    assert exc.value.code == 2
    assert main(['fol-prove', 'P(a)', '--max-depth', '0']) == 3


def test_certificate_tampering(tmp_path):
    path = tmp_path / 'p.json'
    main(['fol-prove', 'Q(a)', '--premise', 'forall x. Q(x)', '--certificate', str(path)])
    with pytest.raises(FOLProofError, match='Unexpected premises'):
        load(path, expected_premises=())
    data = json.loads(path.read_text())
    data['proof']['term'] = 'b'
    path.write_text(json.dumps(data))
    with pytest.raises(FOLProofError, match='Invalid forall_elim'):
        load(path, expected_goal=f('Q(a)'))
    path.write_text('{"schema": 1, "schema": 2}')
    with pytest.raises(FOLProofError, match='Duplicate'):
        load(path)
    path.write_text('invalid json')
    with pytest.raises(FOLProofError, match='Malformed'):
        load(path)
