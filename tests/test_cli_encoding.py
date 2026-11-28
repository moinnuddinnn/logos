import json

import pytest

from logos.cli import main


def test_encode_cli(capsys):
    assert main(['encode', 'P -> Q', '--premise', 'P', '--order', 'postfix']) == 0
    data = json.loads(capsys.readouterr().out)
    assert data['tokens'][2:5] == ['ATOM_0', 'ATOM_1', 'IMPLIES']
    assert data['feature_dim'] == len(data['features'])
    assert data['label_count'] == 17


def test_export_cli(tmp_path, capsys):
    source, output = str(tmp_path / 'source'), str(tmp_path / 'output')
    assert main(['dataset-generate', '--count', '20', '--output', source]) == 0
    capsys.readouterr()
    assert main(['dataset-encode', source, '--output', output]) == 0
    assert 'Encoded dataset saved:' in capsys.readouterr().out


@pytest.mark.parametrize('args', [['encode', 'P', '--max-tokens', '2'], ['encode', 'P @ Q'],
                                  ['dataset-encode', 'missing', '--output', 'unused']])
def test_cli_error(args, capsys):
    with pytest.raises(SystemExit) as exc:
        main(args)
    assert exc.value.code == 2
    assert 'logos: error:' in capsys.readouterr().err
