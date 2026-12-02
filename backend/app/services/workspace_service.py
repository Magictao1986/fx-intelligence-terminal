"""Workspace CRUD over SQLite."""

from __future__ import annotations

import logging
import secrets
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.envelope import iso
from app.core.errors import NotFoundError, ValidationError
from app.db.models import Workspace

logger = logging.getLogger("fx_terminal.workspace")

VALID_MODES = {"terminal", "modern"}


class WorkspaceService:
    def __init__(self, session: Session) -> None:
        self.session = session

    @staticmethod
    def _serialize(ws: Workspace) -> dict[str, Any]:
        return {
            "id": ws.id,
            "name": ws.name,
            "layout_mode": ws.layout_mode,
            "layout_json": ws.layout_json,
            "is_default": ws.is_default,
            "created_at": iso(ws.created_at),
            "updated_at": iso(ws.updated_at),
        }

    def list(self) -> list[dict[str, Any]]:
        rows = self.session.scalars(select(Workspace).order_by(Workspace.created_at)).all()
        return [self._serialize(ws) for ws in rows]

    @staticmethod
    def _validate_mode(mode: str | None) -> None:
        if mode is not None and mode not in VALID_MODES:
            raise ValidationError(f"layout_mode must be one of {sorted(VALID_MODES)}",
                                  detail={"layout_mode": mode})

    def _clear_defaults(self, exclude_id: str | None = None) -> None:
        for ws in self.session.scalars(select(Workspace).where(Workspace.is_default.is_(True))).all():
            if exclude_id is None or ws.id != exclude_id:
                ws.is_default = False

    def create(self, name: str, layout_mode: str = "terminal",
               layout_json: dict[str, Any] | None = None, is_default: bool = False) -> dict[str, Any]:
        self._validate_mode(layout_mode)
        now = datetime.now(timezone.utc)
        ws = Workspace(
            id=f"ws_{secrets.token_hex(3)}", name=name or "Untitled",
            layout_mode=layout_mode, layout_json=layout_json or {"widgets": []},
            is_default=is_default, created_at=now, updated_at=now,
        )
        if is_default:
            self._clear_defaults(exclude_id=ws.id)
        self.session.add(ws)
        self.session.commit()
        return self._serialize(ws)

    def _get(self, ws_id: str) -> Workspace:
        ws = self.session.get(Workspace, ws_id)
        if ws is None:
            raise NotFoundError(f"workspace {ws_id} not found", detail={"id": ws_id})
        return ws

    def update(self, ws_id: str, patch: dict[str, Any]) -> dict[str, Any]:
        ws = self._get(ws_id)
        if "layout_mode" in patch:
            self._validate_mode(patch["layout_mode"])
            ws.layout_mode = patch["layout_mode"]
        if "name" in patch and patch["name"] is not None:
            ws.name = patch["name"]
        if "layout_json" in patch and patch["layout_json"] is not None:
            ws.layout_json = patch["layout_json"]
        if "is_default" in patch:
            ws.is_default = bool(patch["is_default"])
            if ws.is_default:
                self._clear_defaults(exclude_id=ws.id)
        ws.updated_at = datetime.now(timezone.utc)
        self.session.commit()
        return self._serialize(ws)

    def delete(self, ws_id: str) -> dict[str, Any]:
        ws = self._get(ws_id)
        self.session.delete(ws)
        self.session.commit()
        return {"deleted": True}
