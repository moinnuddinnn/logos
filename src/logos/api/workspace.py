"""Local persistent mathematical workspace API."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from logos.api.problem import Problem
from logos.api.reverify import reverify
from logos.storage import history
from logos.storage.repository import MissingRecord, Workspace, workspace_store

router = APIRouter(prefix='/api/workspace')

Store = Annotated[Workspace, Depends(workspace_store)]


class ProjectCreate(BaseModel):

    model_config = ConfigDict(extra='forbid')

    name: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=120
        )
    ]


class SnapshotCreate(BaseModel):

    model_config = ConfigDict(extra='forbid')

    title: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            min_length=1,
            max_length=160
        )
    ]

    notes: str = Field(
        default='',
        max_length=20000
    )

    problem: Problem


@router.get('/projects')
def projects(store: Store):
    return {'items': store.projects()}


@router.post('/projects', status_code=201)
def create_project(payload: ProjectCreate, store: Store):
    return store.create_project(payload.name)


@router.get('/projects/{project_id}/snapshots')
def snapshots(
    project_id: str,
    store: Store,
    q: str = Query(default='', max_length=160),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=100),
):

    try:

        result = store.snapshots(
            project_id,
            q,
            offset,
            limit
        )

        return {
            'items': [
                {
                    'id': item['id'],
                    'title': item['title'],
                    'created_at': item['created_at'],
                    'mode': item['problem']['mode']
                }
                for item in result['items']
            ],
            'has_more': result['has_more']
        }

    except MissingRecord as exc:
        raise HTTPException(404, str(exc)) from exc


@router.post('/projects/{project_id}/snapshots', status_code=201)
def save_snapshot(
    project_id: str,
    payload: SnapshotCreate,
    store: Store
):

    try:

        return store.save(
            project_id,
            payload.title,
            payload.notes,
            payload.problem.model_dump()
        )

    except MissingRecord as exc:
        raise HTTPException(404, str(exc)) from exc


@router.get('/projects/{project_id}/snapshots/{snapshot_id}')
def get_snapshot(
    project_id: str,
    snapshot_id: str,
    store: Store
):

    try:
        return store.get(project_id, snapshot_id)

    except MissingRecord as exc:
        raise HTTPException(404, str(exc)) from exc


@router.delete('/projects/{project_id}/snapshots/{snapshot_id}')
def delete_snapshot(
    project_id: str,
    snapshot_id: str,
    store: Store
):

    try:

        store.delete(project_id, snapshot_id)

        return {'deleted': True}

    except MissingRecord as exc:
        raise HTTPException(404, str(exc)) from exc



class ArchiveRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')

    job_id: str = Field(pattern=r'^[0-9a-f]{32}$')


ATTEMPTS = '/projects/{project_id}/snapshots/{snapshot_id}/attempts'


def history_call(function, *args):
    try:
        return function(*args)

    except MissingRecord as exc:
        raise HTTPException(404, str(exc)) from exc

    except history.HistoryConflict as exc:
        raise HTTPException(409, str(exc)) from exc


@router.get(ATTEMPTS)
def list_attempts(
    project_id: str,
    snapshot_id: str,
    store: Store,
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=20, ge=1, le=50),
):
    return history_call(
        history.listing,
        store, project_id, snapshot_id, offset, limit
    )


@router.post(ATTEMPTS, status_code=201)
def archive_attempt(
    project_id: str,
    snapshot_id: str,
    payload: ArchiveRequest,
    request: Request,
    store: Store
):
    completed = request.app.state.jobs.completed(
        payload.job_id
    )

    return history_call(
        history.archive,
        store, project_id, snapshot_id,
        payload.job_id, completed
    )


@router.get(ATTEMPTS + '/{job_id}')
def attempt_detail(
    project_id: str,
    snapshot_id: str,
    job_id: str,
    store: Store
):
    return history_call(
        history.detail,
        store, project_id, snapshot_id, job_id
    )


@router.post(ATTEMPTS + '/{job_id}/reverify')
def reverify_attempt(
    project_id: str,
    snapshot_id: str,
    job_id: str,
    store: Store
):
    attempt = history_call(
        history.detail,
        store, project_id, snapshot_id, job_id
    )

    return history_call(reverify, attempt)



@router.get('/projects/{project_id}/export')
def download_project(project_id: str, store: Store):
    from starlette.responses import Response

    from logos.storage import portability

    try:
        payload = portability.export_project(store, project_id)
    except MissingRecord as exc:
        raise HTTPException(404, 'Project not found') from exc
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, 'Project export failed') from exc

    return Response(
        content=payload,
        media_type='application/json',
        headers={
            'Content-Disposition': 'attachment; filename="logos-project.json"',
            'Cache-Control': 'no-store'
        }
    )



@router.post('/projects/import', status_code=201)
async def upload_project(request: Request, store: Store):
    from starlette.concurrency import run_in_threadpool

    from logos.storage import portability

    content_type = request.headers.get(
        'content-type', ''
    ).split(';', 1)[0].strip().lower()

    if content_type != 'application/json':
        raise HTTPException(415, 'Expected a JSON project archive')

    payload = bytearray()

    async for chunk in request.stream():
        if len(payload) + len(chunk) > portability.MAX_BYTES:
            raise HTTPException(413, 'Project archive exceeds 32 MB limit')

        payload.extend(chunk)

    try:
        return await run_in_threadpool(
            portability.import_project,
            store,
            bytes(payload)
        )
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, 'Invalid project archive') from exc
