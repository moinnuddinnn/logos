"""Archive server-owned proof jobs against exact immutable snapshots."""

import hashlib
import json

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, defer

from logos import __version__
from logos.storage.models import Attempt, Snapshot
from logos.storage.repository import MissingRecord, now


class HistoryConflict(ValueError):
    pass


def artifact_digest(result):
    if result.get('certificate') is not None:
        payload = json.dumps(
            result['certificate'],
            sort_keys=True,
            ensure_ascii=False,
            separators=(',', ':'),
            allow_nan=False
        )

    elif result.get('source') is not None:
        payload = result['source']

    else:
        return None

    return hashlib.sha256(
        payload.encode('utf-8')
    ).hexdigest()


def scoped_snapshot(session, project_id, snapshot_id):
    row = session.get(Snapshot, snapshot_id)

    if row is None or row.project_id != project_id:
        raise MissingRecord('Snapshot not found')

    return row


def summary(row):
    return {
        key: getattr(row, key)
        for key in (
            'job_id',
            'snapshot_id',
            'status',
            'historical_verified',
            'lean',
            'duration_ms',
            'artifact_sha256',
            'engine_version',
            'created_at'
        )
    }


def detail(store, project_id, snapshot_id, job_id):
    with Session(store.engine) as session:

        snapshot = scoped_snapshot(
            session, project_id, snapshot_id
        )

        row = session.get(
            Attempt, (snapshot_id, job_id)
        )

        if row is None:
            raise MissingRecord('Proof attempt not found')

        return {
            **summary(row),
            'result': row.result,
            'problem': snapshot.problem
        }


def listing(store, project_id, snapshot_id, offset=0, limit=20):
    with Session(store.engine) as session:

        scoped_snapshot(
            session, project_id, snapshot_id
        )

        rows = list(session.scalars(
            select(Attempt)
            .options(defer(Attempt.result))
            .where(Attempt.snapshot_id == snapshot_id)
            .order_by(
                Attempt.created_at.desc(),
                Attempt.job_id.desc()
            )
            .offset(offset)
            .limit(limit + 1)
        ))

        return {
            'items': [
                summary(row)
                for row in rows[:limit]
            ],
            'has_more': len(rows) > limit
        }


def archive(
    store,
    project_id,
    snapshot_id,
    job_id,
    completed
):
    try:
        with Session(store.engine) as session, session.begin():

            snapshot = scoped_snapshot(
                session, project_id, snapshot_id
            )

            row = session.get(
                Attempt, (snapshot_id, job_id)
            )

            if row is not None:
                return summary(row)

            if completed is None:
                raise HistoryConflict(
                    'Job is not completed or has expired'
                )

            if snapshot.problem != completed['request']:
                raise HistoryConflict(
                    'Job does not match the saved mathematical problem'
                )

            result = completed['result']

            row = Attempt(
                snapshot_id=snapshot_id,
                job_id=job_id,
                status=result['status'],
                historical_verified=result['verified'],
                lean=result['lean'],
                duration_ms=completed['duration_ms'],
                artifact_sha256=artifact_digest(result),
                engine_version=__version__,
                created_at=now(),
                result=result
            )

            session.add(row)

            return summary(row)

    except IntegrityError:
        # Concurrent repeats of the same archive are idempotent.
        with Session(store.engine) as session:

            scoped_snapshot(
                session, project_id, snapshot_id
            )

            row = session.get(
                Attempt, (snapshot_id, job_id)
            )

            if row is not None:
                return summary(row)

        raise
