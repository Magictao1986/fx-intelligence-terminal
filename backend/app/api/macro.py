"""Macro + COT REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.envelope import success, status_from_items
from app.services.macro_service import MacroService
from app.api.deps import get_session

router = APIRouter(prefix="/api/v1", tags=["macro"])


@router.get("/macro/series")
def macro_series(session: Session = Depends(get_session)):
    svc = MacroService(session)
    rows = svc.list_series()
    status, counts = status_from_items(rows)
    return success(rows, provider="fred", status=status, status_counts=counts)


@router.get("/macro/observations")
def macro_observations(series_id: str = Query(...), session: Session = Depends(get_session)):
    svc = MacroService(session)
    payload = svc.get_observations(series_id)
    warnings = [payload["note"]] if payload.get("note") else []
    return success({"series_id": payload["series_id"], "observations": payload["observations"]},
                   provider="fred", status=payload["status"], warnings=warnings)


@router.get("/cot")
def cot(session: Session = Depends(get_session)):
    svc = MacroService(session)
    payload = svc.get_cot()
    warnings = [payload["note"]] if payload.get("note") else []
    return success(payload, provider="cftc", status=payload["status"], warnings=warnings)
