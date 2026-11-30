"""Cross-database mathematical project portability regression tests."""

import json
import os
from uuid import uuid4

import pytest

pytest.importorskip('sqlalchemy')
pytest.importorskip('alembic')
pytest.importorskip('fastapi')

from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from logos.api.jobs import solve
from logos.api.problem import Problem
from logos.api.reverify import reverify
from logos.storage.history import (
    HistoryConflict,
    archive,
    artifact_digest,
    detail,
    listing,
)
from logos.storage.manage import backup_sqlite, write_new
from logos.storage.models import Attempt
from logos.storage.portability import export_project, import_project
from logos.storage.repository import Workspace


@pytest.fixture(params=['sqlite', 'postgres'])
def store(request, tmp_path):

    if request.param == 'sqlite':

        workspace = Workspace(tmp_path / 'workspace.sqlite3')

        try:
            yield workspace

        finally:
            workspace.close()

        return

    database_url = os.environ.get('LOGOS_TEST_POSTGRES_URL')

    if not database_url:
        pytest.skip('Dedicated PostgreSQL test server not configured')

    pytest.importorskip('psycopg')

    url = make_url(database_url)

    assert url.drivername == 'postgresql+psycopg'

    schema = 'logos_test_' + uuid4().hex

    engine = create_engine(url)

    with engine.begin() as connection:
        connection.execute(CreateSchema(schema))

    workspace = None

    try:

        isolated_url = url.update_query_dict({
            'options': f'-csearch_path={schema}'
        })

        workspace = Workspace(
            database_url=isolated_url
        )

        yield workspace

    finally:

        if workspace is not None:
            workspace.close()

        with engine.begin() as connection:
            connection.execute(
                DropSchema(schema, cascade=True)
            )

        engine.dispose()


def original_project(store):

    project = store.create_project('Logic')

    problem = Problem(
        goal='P -> P'
    ).model_dump()

    snapshot = store.save(
        project['id'],
        'Identity',
        'Unicode research: ∀ ∃ →',
        problem
    )

    result = solve(problem)

    assert result['verified']

    job_id = uuid4().hex

    archive(
        store,
        project['id'],
        snapshot['id'],
        job_id,
        {
            'request': problem,
            'result': result,
            'duration_ms': 10
        }
    )

    return project, snapshot, result


def test_portable_roundtrip(store):

    project, snapshot, result = original_project(store)

    payload = export_project(
        store,
        project['id']
    )

    imported = import_project(store, payload)

    assert imported['id'] != project['id']

    restored = store.snapshots(
        imported['id']
    )['items'][0]

    assert restored['id'] != snapshot['id']
    assert restored['problem'] == snapshot['problem']
    assert restored['notes'] == snapshot['notes']

    rows = listing(
        store,
        imported['id'],
        restored['id']
    )['items']

    assert len(rows) == 1

    assert rows[0]['status'] == 'IMPORTED'
    assert not rows[0]['historical_verified']
    assert rows[0]['lean'] == 'NOT_RUN'

    attempt = detail(
        store,
        imported['id'],
        restored['id'],
        rows[0]['job_id']
    )

    assert not attempt['result']['verified']

    assert attempt['result']['certificate'] == result['certificate']

    assert attempt['artifact_sha256'] == artifact_digest(result)

    checked = reverify(attempt)

    assert checked['job']['result']['verified']
    assert checked['problem'] == restored['problem']

    # Verify that the imported project can itself be exported.
    exported_again = json.loads(
        export_project(store, imported['id'])
    )

    assert exported_again['snapshots'][0]['attempts'][0]['status'] == 'IMPORTED'


def test_portable_tampering_and_rollback(store):

    project, _, _ = original_project(store)

    payload = json.loads(
        export_project(store, project['id'])
    )

    before = store.projects()

    payload['snapshots'][0]['attempts'][0]['certificate']['goal'] = 'Q'

    with pytest.raises(ValueError, match='fingerprint'):
        import_project(
            store,
            json.dumps(payload).encode('utf-8')
        )

    assert store.projects() == before


def test_fingerprint_is_not_mathematical_verification(store):

    project, _, _ = original_project(store)

    payload = json.loads(
        export_project(store, project['id'])
    )

    # Change the saved mathematical problem while retaining
    # a correctly fingerprinted certificate of another goal.
    payload['snapshots'][0]['problem']['goal'] = 'Q -> Q'

    imported = import_project(
        store,
        json.dumps(payload).encode('utf-8')
    )

    snapshot = store.snapshots(
        imported['id']
    )['items'][0]

    attempt_id = listing(
        store,
        imported['id'],
        snapshot['id']
    )['items'][0]['job_id']

    attempt = detail(
        store,
        imported['id'],
        snapshot['id'],
        attempt_id
    )

    with pytest.raises(
        HistoryConflict,
        match='failed independent reverification'
    ):
        reverify(attempt)


def test_import_rejects_invalid_problem(store):

    project, _, _ = original_project(store)

    payload = json.loads(
        export_project(store, project['id'])
    )

    before = store.projects()

    payload['snapshots'][0]['problem']['goal'] = 'P ->'

    with pytest.raises(ValueError):
        import_project(
            store,
            json.dumps(payload).encode('utf-8')
        )

    assert store.projects() == before


def test_imported_attempt_cascade(store):

    project, _, _ = original_project(store)

    imported = import_project(
        store,
        export_project(store, project['id'])
    )

    snapshot = store.snapshots(
        imported['id']
    )['items'][0]

    store.delete(imported['id'], snapshot['id'])

    with Session(store.engine) as session:

        rows = list(session.scalars(
            select(Attempt).where(
                Attempt.snapshot_id == snapshot['id']
            )
        ))

        assert rows == []


def test_sqlite_backup(tmp_path):

    workspace = Workspace(tmp_path / 'original.sqlite3')

    project = workspace.create_project('Backup test')

    backup = tmp_path / 'backup.sqlite3'

    try:

        backup_sqlite(workspace, backup)

        with pytest.raises(FileExistsError):
            backup_sqlite(workspace, backup)

        restored = Workspace(backup)

        try:
            assert restored.projects() == [project]
        finally:
            restored.close()

    finally:
        workspace.close()


def test_export_never_overwrites(tmp_path):

    path = tmp_path / 'project.json'

    write_new(path, b'original')

    with pytest.raises(FileExistsError):
        write_new(path, b'replacement')

    assert path.read_bytes() == b'original'
