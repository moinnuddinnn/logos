"""Portable research projects; imported artifacts are never trusted proofs."""

import json
from datetime import datetime
from typing import Annotated, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from logos.api.problem import Problem
from logos.storage.history import artifact_digest
from logos.storage.models import Attempt, Project, Snapshot
from logos.storage.repository import MissingRecord

MAX_BYTES = 32_000_000
MAX_SNAPSHOTS = 500
MAX_ATTEMPTS = 2000

Title = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=160
    )
]


class PortableModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class Dated(PortableModel):
    created_at: str = Field(max_length=40)

    @field_validator('created_at')
    @classmethod
    def valid_date(cls, value):
        if datetime.fromisoformat(value).utcoffset() is None:
            raise ValueError('Timezone required')
        return value


class PortableAttempt(Dated):

    job_id: str = Field(pattern=r'^[0-9a-f]{32}$')

    status: Literal[
        'PROVED', 'UNKNOWN', 'COUNTERMODEL',
        'TIMEOUT', 'ERROR', 'IMPORTED'
    ]

    historical_verified: bool

    lean: Literal['PASSED', 'FAILED', 'NOT_RUN']

    duration_ms: int = Field(ge=0, le=2**31 - 1)

    engine_version: str = Field(max_length=40)

    artifact_sha256: str | None = Field(
        pattern=r'^[0-9a-f]{64}$'
    )

    output: str = Field(max_length=1_000_000)

    certificate: dict | None

    source: str | None


class PortableSnapshot(Dated):

    title: Title

    notes: str = Field(max_length=20000)

    problem: Problem

    attempts: list[PortableAttempt] = Field(
        max_length=MAX_ATTEMPTS
    )


class Bundle(Dated):

    format: Literal['logos-project-v1'] = 'logos-project-v1'

    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=120
        )
    ]

    snapshots: list[PortableSnapshot] = Field(
        max_length=MAX_SNAPSHOTS
    )


def encode(value):
    return json.dumps(
        value,
        ensure_ascii=False,
        allow_nan=False,
        separators=(',', ':')
    ).encode('utf-8')


def checked_attempt(item):

    result = {
        'certificate': item.certificate,
        'source': item.source
    }

    if item.certificate is not None and item.source is not None:
        raise ValueError('Attempt contains multiple artifacts')

    if item.certificate is not None and len(encode(item.certificate)) > 4_000_000:
        raise ValueError('Certificate exceeds byte limit')

    if item.source is not None and len(item.source.encode('utf-8')) > 4_000_000:
        raise ValueError('Lean source exceeds byte limit')

    if artifact_digest(result) != item.artifact_sha256:
        raise ValueError('Artifact fingerprint mismatch')

    return result


def export_project(store, project_id):

    with Session(store.engine) as session:

        project = session.get(Project, project_id)

        if project is None:
            raise MissingRecord('Project not found')

        bundle = {
            'format': 'logos-project-v1',
            'name': project.name,
            'created_at': project.created_at,
            'snapshots': []
        }

        used = len(encode(bundle))
        count = 0

        snapshots = session.scalars(
            select(Snapshot)
            .where(Snapshot.project_id == project_id)
            .order_by(Snapshot.created_at, Snapshot.id)
            .limit(MAX_SNAPSHOTS + 1)
            .execution_options(yield_per=1)
        )

        for row in snapshots:

            if len(bundle['snapshots']) >= MAX_SNAPSHOTS:
                raise ValueError('Project exceeds snapshot limit')

            item = {
                'title': row.title,
                'notes': row.notes,
                'problem': row.problem,
                'created_at': row.created_at,
                'attempts': []
            }

            used += len(encode(item)) + 1

            if used > MAX_BYTES:
                raise ValueError('Project exceeds portable byte limit')

            attempts = session.scalars(
                select(Attempt)
                .where(Attempt.snapshot_id == row.id)
                .order_by(Attempt.created_at, Attempt.job_id)
                .execution_options(yield_per=1)
            )

            for attempt in attempts:

                count += 1

                if count > MAX_ATTEMPTS:
                    raise ValueError('Project exceeds attempt limit')

                record = {
                    key: getattr(attempt, key)
                    for key in (
                        'job_id',
                        'status',
                        'historical_verified',
                        'lean',
                        'duration_ms',
                        'engine_version',
                        'artifact_sha256',
                        'created_at'
                    )
                }

                record.update({
                    key: attempt.result.get(key)
                    for key in ('certificate', 'source')
                })

                record['output'] = attempt.result['output']

                checked_attempt(
                    PortableAttempt.model_validate(record)
                )

                used += len(encode(record)) + 1

                if used > MAX_BYTES:
                    raise ValueError('Project exceeds portable byte limit')

                item['attempts'].append(record)

            bundle['snapshots'].append(item)

        payload = encode(bundle)

        if len(payload) > MAX_BYTES:
            raise ValueError('Project exceeds portable byte limit')

        return payload


def unique(pairs):

    result = {}

    for key, value in pairs:

        if key in result:
            raise ValueError('Duplicate JSON field')

        result[key] = value

    return result


def reject_constant(_value):
    raise ValueError('Non-finite JSON value')


def import_project(store, payload):

    if len(payload) > MAX_BYTES:
        raise ValueError('Project exceeds portable byte limit')

    raw = json.loads(
        payload,
        object_pairs_hook=unique,
        parse_constant=reject_constant
    )

    if not isinstance(raw, dict) or raw.get('format') != 'logos-project-v1':
        raise ValueError('Unsupported project format')

    bundle = Bundle.model_validate(raw)

    if sum(len(s.attempts) for s in bundle.snapshots) > MAX_ATTEMPTS:
        raise ValueError('Project exceeds attempt limit')

    pid = uuid4().hex

    with Session(store.engine) as session, session.begin():

        session.add(Project(
            id=pid,
            name=bundle.name,
            created_at=bundle.created_at
        ))

        session.flush()

        for item in bundle.snapshots:

            sid = uuid4().hex

            session.add(Snapshot(
                id=sid,
                project_id=pid,
                title=item.title,
                notes=item.notes,
                problem=item.problem.model_dump(),
                created_at=item.created_at
            ))

            session.flush()

            for attempt in item.attempts:

                result = checked_attempt(attempt)

                output = attempt.output

                if attempt.status != 'IMPORTED':

                    output = (
                        f'Untrusted imported claims: {attempt.status}; '
                        f'verified={attempt.historical_verified}; '
                        f'Lean={attempt.lean}; '
                        f'source job={attempt.job_id}\n'
                        + output
                    )

                if len(output) > 1_000_000:
                    raise ValueError('Imported report exceeds size limit')

                result.update(
                    status='IMPORTED',
                    verified=False,
                    lean='NOT_RUN',
                    output=output
                )

                session.add(Attempt(
                    snapshot_id=sid,
                    job_id=uuid4().hex,
                    status='IMPORTED',
                    historical_verified=False,
                    lean='NOT_RUN',
                    duration_ms=attempt.duration_ms,
                    artifact_sha256=attempt.artifact_sha256,
                    engine_version=attempt.engine_version,
                    created_at=attempt.created_at,
                    result=result
                ))

    return {
        'id': pid,
        'name': bundle.name,
        'snapshots': len(bundle.snapshots)
    }
