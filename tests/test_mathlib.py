import json
import os
from pathlib import Path

import pytest

from logos.cli import main
from logos.lean.translate import LeanError
from logos.library import index, lean, rank

DEMO = Path('examples/mathlib')


@pytest.fixture
def idx():
    return index.load(DEMO / 'demo-index.jsonl')


@pytest.mark.parametrize('query,name', [
    ('addition commutativity', 'Nat.add_comm'),
    ('multiplication commutativity', 'Nat.mul_comm'),
    ('gcd commutativity', 'Nat.gcd_comm'),
    ('prime number 2', 'Nat.prime_two'),
])
def test_retrieval(idx, query, name):
    assert idx.search(query)[0][1].name == name


def test_roundtrip(idx, tmp_path):
    path = tmp_path / 'index.jsonl'
    index.save(idx, path)
    assert index.load(path).lemmas == idx.lemmas
    with pytest.raises(FileExistsError):
        index.save(idx, path)
    assert idx.search('comm', prefix='Int') == []
    assert idx.search('comm') == idx.search('comm')


@pytest.mark.parametrize('name', ['x; exact False.elim', 'foo\naxiom X : False', 'a..b', ''])
def test_bad_name(name):
    with pytest.raises(index.LibraryError):
        index.Lemma(name, 'True')
    with pytest.raises(index.LibraryError):
        lean.proof_source('true', name)


def test_invalid_index(idx, tmp_path):
    with pytest.raises(index.LibraryError):
        index.Index([])
    with pytest.raises(index.LibraryError):
        index.Index([idx.lemmas[0]] * 2)
    with pytest.raises(index.LibraryError):
        index.Lemma('Nat.test', '')
    with pytest.raises(index.LibraryError):
        idx.search('')
    with pytest.raises(index.LibraryError):
        idx.search('add', k=101)
    path = tmp_path / 'bad'
    path.write_text('[]\n')
    with pytest.raises(index.LibraryError):
        index.load(path)


@pytest.mark.parametrize('formula,expected', [
    ('forall x. x=x', '(∀ x0 : Nat, (x0 = x0))'),
    ('exists x. Prime(x)', '(∃ x0 : Nat, (Nat.Prime x0))'),
    ('forall x. forall x. x=x', '(∀ x0 : Nat, (∀ x1 : Nat, (x1 = x1)))'),
    ('Dvd(succ(zero),zero)', '(Dvd.dvd (Nat.succ Nat.zero) Nat.zero)'),
    ('true -> !false', '(True → (¬ False))'),
])
def test_goal_translation(formula, expected):
    assert lean.goal_source(formula) == expected


@pytest.mark.parametrize('formula', ['?x=?x', 'P(zero)', 'a=a', 'add(zero)=zero'])
def test_unsupported_goal(formula):
    with pytest.raises(ValueError):
        lean.goal_source(formula)


def test_extractor(monkeypatch):
    def mock(source, timeout):
        assert 'import Mathlib' in source and '"Nat."' in source
        assert 'thmInfo' in source and timeout == 15
        return 'LOGOS_ROW ' + json.dumps({'name': 'Nat.add_comm', 'statement': 'a+b=b+a'})

    monkeypatch.setattr(lean, 'run_source', mock)
    assert lean.extract('Nat', 10, 15).lemmas[0].name == 'Nat.add_comm'
    with pytest.raises(index.LibraryError):
        lean.extraction_source('Nat"', 10)


@pytest.mark.parametrize('text,expected', [
    ("'logos_library' does not depend on any axioms", []),
    ("'logos_library' depends on axioms: [propext, Classical.choice]",
     ['propext', 'Classical.choice']),
])
def test_axioms(text, expected):
    assert lean.audit_axioms(text) == expected


@pytest.mark.parametrize('text', ["'logos_library' depends on axioms: [sorryAx]", 'missing'])
def test_bad_axioms(text):
    with pytest.raises(index.LibraryError):
        lean.audit_axioms(text)


def test_proof_attempts(idx, monkeypatch):
    calls = []

    def mock(source, timeout):
        calls.append(source)
        if 'theorem' not in source:
            return ''
        if 'Nat.add_comm' in source:
            return "'logos_library' does not depend on any axioms"
        raise LeanError('type mismatch')

    monkeypatch.setattr(lean, 'run_source', mock)
    result = lean.prove('forall x. forall y. add(x,y)=add(y,x)', idx,
                        query='addition commutativity')
    assert result['status'] == 'PROVED' and result['lemma'] == 'Nat.add_comm'
    assert '#print axioms' in result['source'] and 'sorry' not in result['source']
    assert len(calls) == 2
    result = lean.prove('false', idx, query='gcd', k=1)
    assert result['status'] == 'UNKNOWN' and result['attempts']


def test_neural_ranking(idx, tmp_path):
    cases = rank.labels(DEMO / 'train.jsonl', idx)
    model = rank.train(idx, cases, epochs=8)
    path = tmp_path / 'model.json'
    model.save(path)
    loaded = rank.Ranker.load(path)
    assert idx.search('addition', ranker=model) == idx.search('addition', ranker=loaded)
    test = rank.labels(DEMO / 'eval.jsonl', idx)
    for result in (rank.benchmark(idx, test), rank.benchmark(idx, test, ranker=loaded)):
        assert result['queries'] == 4 and 0 <= result['mrr'] <= 1
    path.write_text('{"version":2}')
    with pytest.raises(index.LibraryError):
        rank.Ranker.load(path)


def test_cli(idx, tmp_path, capsys, monkeypatch):
    path = str(DEMO / 'demo-index.jsonl')
    assert main(['mathlib-search', 'add comm', '--index', path]) == 0
    assert json.loads(capsys.readouterr().out)[0]['name'] == 'Nat.add_comm'
    assert main(['mathlib-inspect', 'Nat.add_comm', '--index', path]) == 0
    assert json.loads(capsys.readouterr().out)['name'] == 'Nat.add_comm'
    model = str(tmp_path / 'model.json')
    assert main(['mathlib-train', str(DEMO / 'train.jsonl'), '--index', path,
                 '--output', model, '--epochs', '2']) == 0
    capsys.readouterr()
    assert main(['mathlib-benchmark', str(DEMO / 'eval.jsonl'), '--index', path,
                 '--ranker', model]) == 0
    assert 'neural' in json.loads(capsys.readouterr().out)
    monkeypatch.setattr(lean, 'extract', lambda *args: idx)
    output = tmp_path / 'index.jsonl'
    assert main(['mathlib-index', '--output', str(output)]) == 0
    assert output.exists()
    monkeypatch.setattr(lean, 'run_source',
                        lambda *args: "'logos_library' does not depend on any axioms")
    out = tmp_path / 'Proof.lean'
    assert main(['mathlib-prove', 'forall x. x=x', '--index', path, '--output', str(out)]) == 0
    assert out.exists()


@pytest.mark.skipif(os.getenv('LOGOS_TEST_MATHLIB') != '1', reason='Mathlib opt-in required')
def test_real_mathlib(tmp_path):
    idx = lean.extract(
        'Nat', 2, 300,
        names=('Nat.add_comm', 'Nat.prime_two'),
    )
    assert 'Nat.add_comm' in idx.by_name
    path = tmp_path / 'index.jsonl'
    index.save(idx, path)
    for goal, name in [
        ('forall x. forall y. add(x,y)=add(y,x)', 'Nat.add_comm'),
        ('Prime(succ(succ(zero)))', 'Nat.prime_two'),
    ]:
        result = lean.prove(goal, idx, query=name, k=1, timeout=120)
        assert result['status'] == 'PROVED', result
    with pytest.raises(LeanError):
        lean.run_source(lean.proof_source('false', 'Nat.add_comm'))


def test_targeted_extraction_source():
    source = lean.extraction_source(
        'Nat', 2,
        names=('Nat.add_comm', 'Nat.prime_two'),
    )

    assert 'name == "Nat.add_comm"' in source
    assert 'name == "Nat.prime_two"' in source

    with pytest.raises(index.LibraryError):
        lean.extraction_source(
            'Nat', 2, names=('Int.add_comm',),
        )


def test_mathlib_import_selection():

    assert lean.mathlib_import() == 'import Mathlib\n'

    assert lean.mathlib_import(
        ('Nat.gcd_comm',)
    ) == 'import Mathlib\n'

    assert lean.mathlib_import(
        ('Nat.add_comm', 'Nat.prime_two')
    ).startswith('import Mathlib.Data.Nat.Prime.Basic\n')

    assert lean.mathlib_import(
        ('Nat.add_comm', 'Nat.gcd_comm')
    ) == 'import Mathlib\n'


def test_mathlib_proof_import_selection():

    source = lean.proof_source(
        'forall x y, x+y=y+x',
        'Nat.add_comm'
    )

    assert source.startswith(
        'import Mathlib.Data.Nat.Prime.Basic\n'
    )

    assert '#print axioms logos_library' in source

    source = lean.proof_source(
        'exists x. Coprime(x,zero)',
        'Nat.add_comm'
    )

    assert source.startswith('import Mathlib\n')
