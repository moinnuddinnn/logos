"""Local persistent mathematical workspace API."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from logos.api.problem import Problem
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
