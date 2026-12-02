"""Shared API dependencies."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy.orm import Session

from app.db.session import get_db

__all__ = ["get_db", "Session"]


def get_session() -> Generator[Session, None, None]:
    yield from get_db()
