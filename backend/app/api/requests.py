"""Request body models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class WatchlistAddBody(BaseModel):
    symbol: str = Field(..., min_length=1, max_length=32)


class WatchlistOrderBody(BaseModel):
    symbols: list[str]


class WorkspaceCreateBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    layout_mode: str = "terminal"
    layout_json: dict[str, Any] | None = None
    is_default: bool = False


class WorkspaceUpdateBody(BaseModel):
    name: str | None = None
    layout_mode: str | None = None
    layout_json: dict[str, Any] | None = None
    is_default: bool | None = None
