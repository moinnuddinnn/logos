"""Exercise the workspace through its session and public CLI."""
import json
import shlex

import pytest

from logos.cli import main
from logos.workspace import session as ws


def execute(session, *commands):
    for command in commands:
        assert session.execute(command) == 0


def test_automatic_certificate(tmp_path, capsys):
    session = ws.Session()
    path = shlex.quote(str(tmp_path / 'proof with spaces.json'))
    execute(session, 'goal Q', 'premise P -> Q', 'premise P', 'show',
            f'prove {path}', f'verify {path}')
    assert 'Independently verified: True' in capsys.readouterr().out
    with pytest.raises(ValueError, match='already exists'):
        session.execute(f'prove {path}')
    execute(session, 'drop 2')
    assert session.execute(f'verify {path}') == 2
    assert session.execute('prove') == 1
    assert 'Countermodel:' in capsys.readouterr().out


@pytest.mark.parametrize('strategy,command,model,kind', [
    ('symbolic', 'prove', None, None), ('ann', 'prove', 'ann', None),
    ('uct', 'mcts-prove', None, 'uct'), ('puct', 'mcts-prove', None, 'puct'),
    ('ann-puct', 'mcts-prove', 'ann', 'puct'), ('rl-dfs', 'rl-prove', 'rl', 'dfs'),
    ('rl-puct', 'rl-prove', 'rl', 'puct'),
])
def test_strategy_dispatch(strategy, command, model, kind, monkeypatch):
    session = ws.Session()
    calls = []
    monkeypatch.setattr(ws, 'invoke', lambda args: calls.append(args) or 0)
    execute(session, 'goal P -> P', f'strategy {strategy}', 'set work 500',
            'set ann "models/a b.npz"', 'set seed 7', 'prove')
    args = calls[0]
    assert args[:2] == [command, 'P -> P']
    assert args[args.index('--max-states') + 1] == '500'
    if model:
        assert args[args.index('--model') + 1] == session.options[model]
    if kind:
        assert args[args.index('--strategy') + 1] == kind
        assert args[args.index('--seed') + 1] == '7'


@pytest.mark.parametrize('mode,goal', [
    ('fol', 'forall x. exists y. x=y'),
    ('pa', 'forall x. add(zero,x)=x'),
    ('recursive', 'forall x. add(x,zero)=x'),
])
def test_theory_certificate(tmp_path, mode, goal, capsys):
    session = ws.Session()
    path = shlex.quote(str(tmp_path / 'theory.json'))
    execute(session, f'new {mode}', f'goal {goal}', f'prove {path}', f'verify {path}')
    assert 'Verified: True' in capsys.readouterr().out


def test_manual_proof(tmp_path, capsys):
    session = ws.Session()
    path = shlex.quote(str(tmp_path / 'manual.json'))
    execute(session, 'goal P -> P', 'manual', 'assume P', 'show')
    with pytest.raises(ValueError, match='Finish or abort'):
        session.execute('goal Q')
    with pytest.raises(ValueError, match='undischarged'):
        session.execute('finish')
    execute(session, 'close')
    with pytest.raises(ValueError, match='outside'):
        session.execute('derive reit --refs 1')
    execute(session, 'derive imp_intro --blocks 1', f'finish {path}', f'verify {path}')
    assert session.deduction is None
    assert 'Independently verified: True' in capsys.readouterr().out


def test_manual_recovery():
    session = ws.Session()
    execute(session, 'goal Q', 'premise P', 'manual')
    with pytest.raises(ValueError, match='does not match'):
        session.execute('derive reit --refs 1 --goal Q')
    assert len(session.deduction.lines) == 1
    execute(session, 'abort', 'goal P', 'manual', 'finish')


def test_manual_case_analysis():
    session = ws.Session()
    execute(session, 'goal R', 'premise P | Q', 'premise P -> R', 'premise Q -> R',
            'manual', 'assume P', 'derive imp_elim --refs 2 4', 'close', 'assume Q',
            'derive imp_elim --refs 3 6', 'close', 'derive or_elim --refs 1 --blocks 4 6',
            'finish')


def test_library_and_prediction_dispatch(monkeypatch):
    session = ws.Session()
    calls = []
    monkeypatch.setattr(ws, 'invoke', lambda args: calls.append(args) or 0)
    execute(session, 'goal Q', 'premise P -> Q', 'predict', 'new mathlib',
            'goal forall x. forall y. add(x,y)=add(y,x)', 'set query Nat.add_comm',
            'set index examples/mathlib/demo-index.jsonl', 'set ranker rank.json',
            'search addition commutativity', 'prove')
    assert calls[0][0] == 'predict-rule'
    assert calls[1][:2] == ['mathlib-search', 'addition commutativity']
    assert calls[2][0] == 'mathlib-prove'
    assert calls[2][-2:] == ['--query', 'Nat.add_comm']
    execute(session, 'set query -', 'set ranker -', 'prove')
    assert '--query' not in calls[-1] and '--ranker' not in calls[-1]


def test_lean_checks_problem_first(monkeypatch):
    session = ws.Session(goal='P -> P')
    calls = []
    monkeypatch.setattr(ws, 'invoke', lambda args: calls.append(args) or 0)
    execute(session, 'lean proof.json')
    assert calls == [['verify', 'proof.json', '--goal', 'P -> P', '--theorem'],
                     ['lean-verify', 'proof.json', '--kind', 'prop']]
    monkeypatch.setattr(ws, 'invoke', lambda args: 2)
    assert session.execute('lean proof.json') == 2


def test_report(tmp_path, capsys):
    path = tmp_path / 'report.json'
    path.write_text(json.dumps({'summary': {'symbolic': {
        'proved': 3, 'valid_trials': 4, 'work': 23, 'seconds': 0.1}}}))
    execute(ws.Session(), f'report {shlex.quote(str(path))}')
    assert '75.0%' in capsys.readouterr().out
    path.write_text('{"summary":{"symbolic":{"proved":5,"valid_trials":4}}}')
    with pytest.raises(ValueError, match='Invalid benchmark'):
        ws.benchmark_report(path)


@pytest.mark.parametrize('command', [
    'prove', 'predict', 'verify x.json', 'drop 0', 'new invalid', 'strategy invalid',
    'set depth 999', 'set wrong x', 'set index', 'goal (', 'manual', 'close',
    'tools workspace', 'tools sh', 'unknown', 'search',
])
def test_errors(command):
    with pytest.raises(ValueError):
        ws.Session().execute(command)


def test_invalid_theory_operations():
    session = ws.Session()
    execute(session, 'new pa', 'goal zero=zero')
    for command in ('premise zero=zero', 'predict', 'manual', 'strategy ann'):
        with pytest.raises(ValueError):
            session.execute(command)
    execute(session, 'new mathlib', 'goal zero=zero')
    for command in ('verify proof.json', 'lean proof.json'):
        with pytest.raises(ValueError):
            session.execute(command)


def test_cli_script(tmp_path, capsys):
    script = tmp_path / 'workspace.txt'
    script.write_text('goal P -> P\nprove\nquit\n')
    assert main(['workspace', '--script', str(script)]) == 0
    assert 'Independently verified: True' in capsys.readouterr().out
    script.write_text('goal P\nprove\n')
    assert main(['workspace', '--script', str(script)]) == 1
    assert 'Workspace line 2' in capsys.readouterr().out
    script.write_text('prove\n')
    assert main(['workspace', '--script', str(script)]) == 2
    assert main(['workspace', '--script', str(tmp_path / 'missing')]) == 2
    assert main(['workspace', '--script', 'examples/workspace/demo.txt']) == 0


def test_interactive(monkeypatch, capsys):
    commands = iter(['unknown', 'goal P', 'prove', 'goal P -> P', 'prove', 'quit'])
    monkeypatch.setattr('builtins.input', lambda prompt: next(commands))
    assert main(['workspace']) == 0
    output = capsys.readouterr().out
    assert 'Unknown workspace command' in output
    assert 'Command returned 1' in output
    assert 'Independently verified: True' in output


def test_real_mcts_workspace(capsys):
    execute(ws.Session(), 'goal P -> P', 'strategy uct', 'prove')
    assert 'Independently verified: True' in capsys.readouterr().out


def test_tools(capsys):
    execute(ws.Session(), 'tools rules')
    assert 'imp_intro' in capsys.readouterr().out


def test_output_path(tmp_path):
    with pytest.raises(ValueError, match='parent'):
        ws.destination(shlex.quote(str(tmp_path / 'missing' / 'proof.json')))
    with pytest.raises(ValueError, match='one'):
        ws.destination('a b')
    assert ws.destination('') is None


def test_eof(monkeypatch):
    def eof(prompt):
        raise EOFError
    monkeypatch.setattr('builtins.input', eof)
    assert main(['workspace']) == 0


def test_manual_prediction_context(monkeypatch):
    session = ws.Session()
    calls = []
    monkeypatch.setattr(ws, 'invoke', lambda args: calls.append(args) or 0)
    execute(session, 'goal P -> P', 'manual', 'assume P', 'predict P', 'close',
            'predict')
    assert calls[0][1:4] == ['P', '--premise', 'P']
    assert calls[0][calls[0].index('--scope-depth') + 1] == '1'
    assert '--premise' not in calls[1]
    assert calls[1][2:5] == ['--block', 'P', 'P']


def test_neural_workspace(tmp_path, capsys):
    np = pytest.importorskip('numpy')
    from logos.neural.encoding import FEATURE_NAMES, LABELS
    from logos.neural.mlp import MLP
    from logos.neural.rl_policy import ActorCritic
    from logos.training.ann import save_model

    width = len(FEATURE_NAMES)
    ann, rl = tmp_path / 'ann.npz', tmp_path / 'rl.npz'
    save_model(ann, MLP((width, len(LABELS))), np.zeros(width), np.ones(width), 0)
    ActorCritic(4).save(rl)
    session = ws.Session()
    execute(session, f'set ann {shlex.quote(str(ann))}', f'set rl {shlex.quote(str(rl))}',
            'goal P -> P', 'predict', 'strategy ann', 'prove', 'strategy ann-puct', 'prove',
            'strategy rl-dfs', 'prove', 'strategy rl-puct', 'prove')
    assert capsys.readouterr().out.count('Independently verified: True') == 4
