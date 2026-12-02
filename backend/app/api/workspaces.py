"""Workspace REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, status as http_status
from sqlalchemy.orm import Session

from app.core.envelope import control_success
from app.services.workspace_service import WorkspaceService
from app.api.deps import get_session
from app.api.requests import WorkspaceCreateBody, WorkspaceUpdateBody

router = APIRouter(prefix="/api/v1/workspaces", tags=["workspaces"])


@router.get("")
def list_workspaces(session: Session = Depends(get_session)):
    svc = WorkspaceService(session)
    return control_success(svc.list(), provider="local")


@router.post("", status_code=http_status.HTTP_201_CREATED)
def create_workspace(body: WorkspaceCreateBody, session: Session = Depends(get_session)):
    svc = WorkspaceService(session)
    return control_success(svc.create(body.name, body.layout_mode, body.layout_json, body.is_default),
                           provider="local")


@router.put("/{ws_id}")
def update_workspace(ws_id: str, body: WorkspaceUpdateBody, session: Session = Depends(get_session)):
    svc = WorkspaceService(session)
    return control_success(svc.update(ws_id, body.model_dump(exclude_unset=True)), provider="local")


@router.delete("/{ws_id}")
def delete_workspace(ws_id: str, session: Session = Depends(get_session)):
    svc = WorkspaceService(session)
    return control_success(svc.delete(ws_id), provider="local")
