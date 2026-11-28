import pytest

from logos.cli import main


def test_export_and_check(tmp_path, capsys):
    path = str(tmp_path / 'certificate.json')
    assert main(['deduce', 'examples/proofs/identity.json', '--certificate', path]) == 0
    assert 'Certificate saved:' in capsys.readouterr().out
    assert main(['verify', path, '--goal', 'P -> P', '--theorem']) == 0
    output = capsys.readouterr().out
    assert 'Verified: True' in output
    assert 'Checked lines: 2' in output
    assert 'Used premise lines: (none)' in output
    assert 'SHA-256:' in output


def test_verify_argument(tmp_path, capsys):
    path = str(tmp_path / 'argument.json')
    main(['deduce', 'examples/proofs/modus-ponens.json', '--certificate', path])
    capsys.readouterr()
    assert main(['verify', path, '--goal', 'Q', '--premise', 'P -> Q', '--premise', 'P']) == 0
    assert 'Used premise lines: 1, 2' in capsys.readouterr().out
    for flags in (['--theorem'], ['--goal', 'R'], ['--premise', 'P'],
                  ['--theorem', '--premise', 'P']):
        with pytest.raises(SystemExit) as exc:
            main(['verify', path, *flags])
        assert exc.value.code == 2
        assert 'logos: error:' in capsys.readouterr().err


def test_bad_certificate(tmp_path, capsys):
    path = tmp_path / 'bad.json'
    path.write_text('{}')
    with pytest.raises(SystemExit) as exc:
        main(['verify', str(path)])
    assert exc.value.code == 2
    assert 'Invalid certificate' in capsys.readouterr().err
