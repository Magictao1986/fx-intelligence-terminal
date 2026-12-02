"""Macro + COT orchestration (FRED, CFTC)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import DataStatus
from app.core.errors import NotFoundError
from app.db.models import MacroObservation, MacroSeries
from app.services.state import get_manager

logger = logging.getLogger("fx_terminal.macro")


class MacroService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.manager = get_manager()

    def list_series(self) -> list[dict[str, Any]]:
        rows = self.manager.fred.list_series()
        valid_columns = {c.name for c in MacroSeries.__table__.columns}
        # Sync registry into the DB (idempotent).
        for row in rows:
            existing = self.session.get(MacroSeries, row["series_id"])
            if existing is None:
                db_row = {k: v for k, v in row.items() if k in valid_columns}
                self.session.add(MacroSeries(**db_row))
            else:
                existing.name = row["name"]
                existing.country = row["country"]
                existing.frequency = row["frequency"]
                existing.unit = row["unit"]
                existing.source = row["source"]
                existing.status = row["status"]
                existing.requires_api_key = row["requires_api_key"]
                existing.note = row["note"]
        self.session.commit()
        return rows

    def get_observations(self, series_id: str) -> dict[str, Any]:
        registry = {r["series_id"]: r for r in self.manager.fred.list_series()}
        if series_id not in registry:
            raise NotFoundError(f"unknown macro series {series_id}", detail={"series_id": series_id})

        result = self.manager.fred.get_observations(series_id)
        observations = result["observations"]

        # Persist fresh observations (idempotent on series_id + date).
        if observations:
            for obs in observations:
                existing = self.session.scalar(select(MacroObservation).where(
                    MacroObservation.series_id == series_id,
                    MacroObservation.date == obs["date"]))
                if existing is None:
                    self.session.add(MacroObservation(
                        series_id=series_id, date=obs["date"], value=obs["value"],
                        release_date=obs["release_date"], is_revised=obs["is_revised"],
                    ))
            self.session.commit()

        return {
            "series_id": series_id,
            "observations": observations,
            "status": result["status"],
            "note": result["note"],
        }

    def get_cot(self) -> dict[str, Any]:
        return self.manager.cftc.get_report()
