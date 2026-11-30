"""Database-backed mathematical workspace repository."""

import os
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from threading import Lock
from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, create_engine, event, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from logos.storage.models import Project, Snapshot


class WorkspaceConfigurationError(ValueError):
    pass


class MissingRecord(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat()


def project_data(row):
    return {
        'id': row.id,
        'name': row.name,
        'created_at': row.created_at
    }


def snapshot_data(row):
    return {
        'id': row.id,
        'project_id': row.project_id,
        'title': row.title,
        'notes': row.notes,
        'problem': row.problem,
        'created_at': row.created_at
    }


class Workspace:

    def __init__(self, path=None, *, database_url=None):

        if database_url is not None:

            if path is not None:
                raise WorkspaceConfigurationError(
                    'Configure either a SQLite path or PostgreSQL URL'
                )

            url = make_url(database_url)

            if url.drivername != 'postgresql+psycopg':
                raise WorkspaceConfigurationError(
                    'PostgreSQL requires the postgresql+psycopg driver'
                )

            self.engine = create_engine(
                url,
                pool_pre_ping=True,
                connect_args={'connect_timeout': 10}
            )

        else:

            if path is None:
                raise WorkspaceConfigurationError(
                    'SQLite database path is required'
                )

            path = Path(path).expanduser().resolve()
            path.parent.mkdir(parents=True, exist_ok=True)

            self.engine = create_engine(
                URL.create('sqlite', database=str(path)),
                connect_args={'timeout': 10}
            )

            @event.listens_for(self.engine, 'connect')
            def enable_foreign_keys(connection, _record):
                cursor = connection.cursor()
                cursor.execute('PRAGMA foreign_keys=ON')
                cursor.close()

        config = Config()

        config.set_main_option(
            'script_location',
            str(
                Path(__file__).with_name('migrations')
            ).replace('%', '%%')
        )

        try:
            with self.engine.begin() as connection:
                config.attributes['connection'] = connection
                command.upgrade(config, 'head')

        except Exception:
            self.engine.dispose()
            raise

    def close(self):
        self.engine.dispose()

    def projects(self):

        with Session(self.engine) as session:

            rows = session.scalars(
                select(Project).order_by(
                    Project.created_at,
                    Project.id
                )
            )

            return [
                project_data(row)
                for row in rows
            ]

    def create_project(self, name):

        with (
            Session(
                self.engine,
                expire_on_commit=False
            ) as session,

            session.begin()
        ):

            row = Project(
                id=uuid4().hex,
                name=name,
                created_at=now()
            )

            session.add(row)

            return project_data(row)

    def save(self, project_id, title, notes, problem):

        with (
            Session(
                self.engine,
                expire_on_commit=False
            ) as session,

            session.begin()
        ):

            if session.get(Project, project_id) is None:
                raise MissingRecord('Project not found')

            row = Snapshot(
                id=uuid4().hex,
                project_id=project_id,
                title=title,
                notes=notes,
                problem=problem,
                created_at=now()
            )

            session.add(row)

            return snapshot_data(row)

    def snapshots(
        self,
        project_id,
        query='',
        offset=0,
        limit=50
    ):

        with Session(self.engine) as session:

            if session.get(Project, project_id) is None:
                raise MissingRecord('Project not found')

            stmt = select(Snapshot).where(
                Snapshot.project_id == project_id
            )

            if query:

                stmt = stmt.where(
                    Snapshot.title.icontains(
                        query,
                        autoescape=True
                    )
                )

            rows = list(
                session.scalars(
                    stmt.order_by(
                        Snapshot.created_at.desc(),
                        Snapshot.id.desc()
                    ).offset(offset).limit(limit + 1)
                )
            )

            return {
                'items': [
                    snapshot_data(row)
                    for row in rows[:limit]
                ],

                'has_more': len(rows) > limit
            }

    def get(self, project_id, snapshot_id):

        with Session(self.engine) as session:

            row = session.get(
                Snapshot,
                snapshot_id
            )

            if row is None or row.project_id != project_id:
                raise MissingRecord('Snapshot not found')

            return snapshot_data(row)

    def delete(self, project_id, snapshot_id):

        with Session(self.engine) as session, session.begin():

            row = session.get(
                Snapshot,
                snapshot_id
            )

            if row is None or row.project_id != project_id:
                raise MissingRecord('Snapshot not found')

            session.delete(row)


_lock = Lock()


@lru_cache(maxsize=1)
def _open(path=None, database_url=None):
    return Workspace(path, database_url=database_url)


def workspace_store():

    database_url = os.environ.get('LOGOS_WORKSPACE_URL')

    if database_url:

        if os.environ.get('LOGOS_WORKSPACE_DB'):
            raise WorkspaceConfigurationError(
                'SQLite path and PostgreSQL URL cannot both be configured'
            )

        with _lock:
            return _open(database_url=database_url)

    data = Path(
        os.environ.get('XDG_DATA_HOME')
        or Path.home() / '.local/share'
    )

    path = (
        os.environ.get('LOGOS_WORKSPACE_DB')
        or data / 'logos/workspace.sqlite3'
    )

    with _lock:

        return _open(
            str(Path(path).expanduser().resolve())
        )
