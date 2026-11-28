import shutil
import subprocess
from pathlib import Path

import pytest

from logos.arithmetic import certificate as pa_certificate
from logos.arithmetic.prover import prove as pa_prove
from logos.cli import main
from logos.lean import bridge
from logos.lean.translate import LeanError, export_fol, export_prop
from logos.parser.first_order import parse_formula
from logos.parser.parser import parse
from logos.search.fol_prover import prove as fol_prove
from logos.search.prover import prove
from logos.verification import fol_certificate
from logos.verification.certificate import save_certificate
from logos.verification.fol_kernel import ProofNode

PROP = [
    ('P -> P', ()), ('(P & Q) -> (Q & P)', ()), ('P | !P', ()),
    ('R', ('P | Q', 'P -> R', 'Q -> R')), ('!P', ('P -> Q', '!Q')),
    ('!(P & Q) <-> (!P | !Q)', ()), ('Q', ('false',)), ('true', ()),
    ('P -> (Q -> P)', ()), ('((P -> Q) -> P) -> P', ()),
]
FOL = [
    ('forall x. x=x', ()), ('forall x. exists y. x=y', ()),
    ('Q(a)', ('forall x. P(x) -> Q(x)', 'P(a)')),
    ('exists x. Q(x)', ('exists x. P(x)', 'forall x. P(x) -> Q(x)')),
    ('P(f(b))', ('a=b', 'P(f(a))')), ('a=c', ('a=b', 'b=c')),
    ('b=a', ('a=b',)), ('P(a) | !P(a)', ()), ('exists x. x=x', ()),
    ('P(f(?z))', ('forall x. P(x)',)), ('forall x. P(x) -> P(x)', ()),
]
PA = [
    'forall x. add(zero,x)=x', 'forall x. forall y. add(x,y)=add(y,x)',
    'forall x. forall y. forall z. add(add(x,y),z)=add(x,add(y,z))',
    'forall x. mul(x,succ(zero))=x', 'forall x. !(succ(x)=zero)',
    'mul(succ(succ(zero)),succ(succ(zero)))=succ(succ(succ(succ(zero))))',
]


def prop_source(goal, premises):
    result = prove(parse(goal), tuple(map(parse, premises)))
    assert result.proof is not None
    return export_prop(result.proof)


def fol_source(goal, premises):
    goal = parse_formula(goal)
    premises = tuple(map(parse_formula, premises))
    result = fol_prove(goal, premises)
    assert result.proof is not None
    return export_fol(result.proof, premises, goal)


def pa_source(goal):
    result = pa_prove(parse_formula(goal))
    assert result.proof is not None
    return export_fol(result.proof, result.premises, result.proof.formula, theory='pa')


CASES = [(prop_source, row) for row in PROP] + [(fol_source, row) for row in FOL] + [
    (pa_source, (goal,)) for goal in PA]


@pytest.mark.parametrize('factory,args', CASES)
def test_generate(factory, args):
    source = factory(*args)
    assert source.startswith('import Lean\n')
    assert 'theorem logos_export' in source
    assert 'sorry' not in source and 'admit' not in source
    assert source == factory(*args)


@pytest.mark.skipif(shutil.which('lean') is None, reason='Lean executable unavailable')
@pytest.mark.parametrize('factory,args', CASES)
def test_real_lean(factory, args):
    bridge.check_source(factory(*args))


def test_explicit_proof_constructs():
    assert 'Classical.byContradiction' in prop_source('P | !P', ())
    assert 'Exists.elim' in fol_source('exists x. Q(x)', (
        'exists x. P(x)', 'forall x. P(x) -> Q(x)'))
    assert 'Eq.mp' in fol_source('P(b)', ('a=b', 'P(a)'))
    source = pa_source('forall x. forall y. add(x,y)=add(y,x)')
    assert 'Nat.rec (motive :=' in source
    assert 'Nat.add_comm' not in source
    assert '(h0 :' not in source.split(':= by')[0]


def test_symbol_hygiene():
    source = fol_source('forall x. theorem(x) -> theorem(x)', ())
    assert 'theorem(' not in source
    assert '(p0 : D → Prop)' in source


def test_certificate_cli(tmp_path, capsys, monkeypatch):
    prop = tmp_path / 'prop.json'
    save_certificate(prove(parse('P -> P')).proof, prop)
    out = tmp_path / 'Generated.lean'
    assert main(['lean-export', str(prop), '--kind', 'prop', '--output', str(out)]) == 0
    assert 'NOT RUN' in capsys.readouterr().out
    assert out.read_text() == bridge.translate_certificate(prop, 'prop')
    with pytest.raises(SystemExit):
        main(['lean-export', str(prop), '--kind', 'prop', '--output', str(out)])
    monkeypatch.setattr(bridge.subprocess, 'run', lambda *a, **kw: subprocess.CompletedProcess(
        a, 0, stdout='', stderr=''))
    assert main(['lean-verify', str(prop), '--kind', 'prop']) == 0
    assert 'PASSED' in capsys.readouterr().out
    assert main(['lean-info']) == 0


def test_theory_certificate(tmp_path):
    result = pa_prove(parse_formula(PA[0]))
    path = tmp_path / 'pa.json'
    pa_certificate.save(path, result.proof, result.premises, result.proof.formula)
    assert 'Nat.rec' in bridge.translate_certificate(path, 'pa')
    with pytest.raises(ValueError):
        bridge.translate_certificate(path, 'recursive')
    f = parse_formula('zero=succ(zero)')
    bad = tmp_path / 'bad.json'
    fol_certificate.save(bad, ProofNode(f, 'hyp'), (f,), f)
    assert 'theorem logos_export' in bridge.translate_certificate(bad, 'fol')
    with pytest.raises(ValueError):
        bridge.translate_certificate(bad, 'pa')


def test_subprocess_errors(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(bridge.subprocess, 'run', missing)
    with pytest.raises(LeanError, match='not found'):
        bridge.version()
    with pytest.raises(LeanError, match='Timeout must'):
        bridge.version(timeout=0)

    def timed(*args, **kwargs):
        raise subprocess.TimeoutExpired('lean', 1)

    monkeypatch.setattr(bridge.subprocess, 'run', timed)
    with pytest.raises(LeanError, match='timed out'):
        bridge.version(timeout=1)
    monkeypatch.setattr(bridge.subprocess, 'run', lambda *a, **kw: subprocess.CompletedProcess(
        a, 1, stdout='type mismatch', stderr=''))
    with pytest.raises(LeanError, match='type mismatch'):
        bridge.check_source('invalid')


def test_temp_source(monkeypatch):
    paths = []

    def run(args, **kwargs):
        assert kwargs['check'] is False
        path = Path(args[1])
        assert path.read_text() == 'import Lean'
        paths.append(path)
        return subprocess.CompletedProcess(args, 0, stdout='', stderr='')

    monkeypatch.setattr(bridge.subprocess, 'run', run)
    bridge.check_source('import Lean')
    assert not paths[0].exists()


@pytest.mark.skipif(shutil.which('lean') is None, reason='Lean executable unavailable')
def test_real_lean_rejects_sorry():
    source = 'import Lean\nset_option warningAsError true\ntheorem bad : False := by sorry\n'
    with pytest.raises(LeanError):
        bridge.check_source(source)
