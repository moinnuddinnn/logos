"""Persistent workspace and migration regression tests."""

import pytest

pytest.importorskip('sqlalchemy')
pytest.importorskip('alembic')

from sqlalchemy import text

from logos.storage.repository import MissingRecord, Workspace


def test_persistence(tmp_path):

    path = tmp_path / 'data.sqlite3'

    store = Workspace(path)

    project = store.create_project('Mathematical Logic')

    problem = {
        'goal': '∀ x, x=x',
        'mode': 'fol',
        'premises': []
    }

    snapshot = store.save(
        project['id'],
        'Equality',
        'Research notes',
        problem
    )

    store.close()

    # Reopen the database using a completely new engine.
    store = Workspace(path)

    assert store.projects() == [project]

    assert store.get(
        project['id'],
        snapshot['id']
    ) == snapshot

    with store.engine.connect() as connection:

        revision = connection.execute(
            text('SELECT version_num FROM alembic_version')
        ).scalar_one()

        assert revision == '0002_proof_history'

    store.close()


def test_search_and_isolation(tmp_path):

    store = Workspace(tmp_path / 'data.sqlite3')

    p = store.create_project('Logic')['id']
    q = store.create_project('Arithmetic')['id']

    a = store.save(
        p,
        '100% equality',
        '',
        {'goal': 'P'}
    )

    store.save(p, 'Other', '', {'goal': 'Q'})

    store.save(q, '100% equality', '', {'goal': 'R'})

    assert store.snapshots(
        p, '%'
    )['items'] == [a]

    assert store.snapshots(
        p, 'EQUALITY'
    )['items'] == [a]

    assert store.snapshots(
        p, limit=1
    )['has_more']

    assert len(
        store.snapshots(
            p, offset=1, limit=1
        )['items']
    ) == 1

    with pytest.raises(MissingRecord):
        store.get(q, a['id'])

    with pytest.raises(MissingRecord):
        store.delete(q, a['id'])

    store.delete(p, a['id'])

    with pytest.raises(MissingRecord):
        store.get(p, a['id'])

    store.close()


def test_proof_history_migration_preserves_snapshots(tmp_path):

    from pathlib import Path

    from alembic import command
    from alembic.config import Config
    from sqlalchemy import inspect

    from logos.storage import repository

    path = tmp_path / 'migration.sqlite3'

    store = Workspace(path)

    project = store.create_project('Logic')

    saved = store.save(
        project['id'],
        'Identity',
        'Existing research',
        {'goal': 'P -> P'}
    )

    config = Config()

    config.set_main_option(
        'script_location',
        str(
            Path(repository.__file__).with_name('migrations')
        ).replace('%', '%%')
    )

    # Only this isolated test database is downgraded.
    with store.engine.begin() as connection:
        config.attributes['connection'] = connection
        command.downgrade(config, '0001_workspace')

    assert 'proof_attempts' not in inspect(
        store.engine
    ).get_table_names()

    store.close()

    store = Workspace(path)

    assert store.get(
        project['id'], saved['id']
    ) == saved

    assert 'proof_attempts' in inspect(
        store.engine
    ).get_table_names()

    store.close()
