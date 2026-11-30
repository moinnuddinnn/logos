"""Local mathematical workspace administration."""

import argparse
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from logos.storage.portability import (
    MAX_BYTES,
    export_project,
    import_project,
)
from logos.storage.repository import workspace_store


def write_new(path, payload):

    path = Path(path).expanduser()

    fd = os.open(
        path,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600
    )

    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(payload)

    except BaseException:
        path.unlink(missing_ok=True)
        raise


def backup_sqlite(store, destination):

    if store.engine.dialect.name != 'sqlite':
        raise ValueError(
            'SQLite backup is unavailable for PostgreSQL; use pg_dump'
        )

    source = Path(
        store.engine.url.database
    ).resolve()

    destination = Path(destination).expanduser()

    fd = os.open(
        destination,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600
    )

    os.close(fd)

    try:

        with closing(sqlite3.connect(
            source.as_uri() + '?mode=ro',
            uri=True
        )) as src, closing(sqlite3.connect(destination)) as dst:

            src.backup(dst)

            integrity = dst.execute(
                'PRAGMA integrity_check'
            ).fetchone()[0]

            if integrity != 'ok':
                raise ValueError(
                    'Backup failed SQLite integrity check'
                )

    except BaseException:
        destination.unlink(missing_ok=True)
        raise


def main(argv=None):

    parser = argparse.ArgumentParser(
        description='LOGOS mathematical workspace administration'
    )

    commands = parser.add_subparsers(
        dest='command',
        required=True
    )

    commands.add_parser('list')

    export = commands.add_parser('export')
    export.add_argument('project_id')
    export.add_argument('file')

    restore = commands.add_parser('import')
    restore.add_argument('file')

    backup = commands.add_parser('backup')
    backup.add_argument('file')

    args = parser.parse_args(argv)

    store = None

    try:

        store = workspace_store()

        if args.command == 'list':

            for row in store.projects():
                print(row['id'], row['name'], sep='\t')

        elif args.command == 'export':

            payload = export_project(
                store,
                args.project_id
            )

            write_new(args.file, payload)

            print('Project exported:', args.file)

        elif args.command == 'import':

            with Path(args.file).expanduser().open('rb') as stream:
                payload = stream.read(MAX_BYTES + 1)

            result = import_project(store, payload)

            print('Imported project:', result['name'])
            print('Project ID:', result['id'])
            print('Snapshots:', result['snapshots'])

        elif args.command == 'backup':

            backup_sqlite(store, args.file)

            print('SQLite backup created:', args.file)

        return 0

    except SQLAlchemyError:
        print(
            'Database operation failed. Check configuration and storage.',
            file=sys.stderr
        )
        return 1

    except ModuleNotFoundError:
        print(
            'Required database driver unavailable. Check optional dependencies.',
            file=sys.stderr
        )
        return 1

    except (ValueError, OSError, RecursionError) as exc:
        print(f'Workspace error: {exc}', file=sys.stderr)
        return 1

    finally:

        if store is not None:
            store.close()


if __name__ == '__main__':
    raise SystemExit(main())
