"""Watchlist REST endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status as http_status
from sqlalchemy.orm import Session

from app.core.envelope import control_success
from app.services.watchlist_service import WatchlistService
from app.api.deps import get_session
from app.api.requests import WatchlistAddBody, WatchlistOrderBody

router = APIRouter(prefix="/api/v1/watchlist", tags=["watchlist"])


@router.get("")
def get_watchlist(session: Session = Depends(get_session)):
    svc = WatchlistService(session)
    return control_success(svc.get(), provider="local")


@router.post("", status_code=http_status.HTTP_201_CREATED)
def add_to_watchlist(body: WatchlistAddBody, session: Session = Depends(get_session)):
    svc = WatchlistService(session)
    return control_success(svc.add(body.symbol), provider="local")


@router.delete("")
def remove_from_watchlist(symbol: str = Query(...), session: Session = Depends(get_session)):
    svc = WatchlistService(session)
    return control_success(svc.remove(symbol), provider="local")


@router.put("/order")
def reorder_watchlist(body: WatchlistOrderBody, session: Session = Depends(get_session)):
    svc = WatchlistService(session)
    return control_success(svc.reorder(body.symbols), provider="local")
