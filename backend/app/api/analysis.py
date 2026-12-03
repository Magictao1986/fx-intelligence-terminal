"""Analysis REST endpoints: strength, correlation, volatility, indicators."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.envelope import success
from app.services.analysis_service import AnalysisService, DEFAULT_CORRELATION
from app.api.deps import get_session

router = APIRouter(prefix="/api/v1", tags=["analysis"])


@router.get("/currency-strength")
def currency_strength(timeframe: str = Query("1D"), session: Session = Depends(get_session)):
    svc = AnalysisService(session)
    payload = svc.currency_strength(timeframe)
    return success(payload, provider=payload["source"]["provider"],
                   status=payload["source"]["status"], warnings=payload.get("warnings"),
                   extra_meta={"coverage": payload.get("coverage")})


@router.get("/correlation")
def correlation(
    symbols: str | None = Query(None),
    window: int = Query(100, ge=10, le=500),
    method: str = Query("pearson"),
    timeframe: str = Query("1D"),
    session: Session = Depends(get_session),
):
    svc = AnalysisService(session)
    parsed = [s.strip() for s in (symbols or "").split(",") if s.strip()] or DEFAULT_CORRELATION
    payload = svc.correlation(parsed, window=window, method=method, timeframe=timeframe)
    return success(payload, provider="mixed", warnings=payload.get("coverage", {}).get("missing", []) and ["PARTIAL_DATA"] or [],
                   extra_meta={"coverage": payload.get("coverage")})


@router.get("/volatility")
def volatility(
    timeframe: str = Query("1D"),
    window: int = Query(20, ge=5, le=250),
    session: Session = Depends(get_session),
):
    svc = AnalysisService(session)
    rows = svc.volatility(timeframe=timeframe, window=window)
    status = rows[0]["status"] if rows else "UNAVAILABLE"
    provider = rows[0]["provider"] if rows else "mixed"
    return success(rows, provider=provider, status=status,
                   warnings=svc.last_analysis_meta.get("warnings"),
                   extra_meta={"coverage": svc.last_analysis_meta.get("coverage")})


@router.get("/indicators")
def indicators(
    symbol: str = Query(...),
    timeframe: str = Query("1D"),
    indicators: str | None = Query(None),
    session: Session = Depends(get_session),
):
    svc = AnalysisService(session)
    keys = [k.strip() for k in (indicators or "ema20,rsi,macd").split(",") if k.strip()]
    payload = svc.indicators(symbol, timeframe, keys)
    return success(payload, provider=payload["provenance"]["provider"] if payload["provenance"] else "mixed",
                   status=payload["provenance"]["status"] if payload["provenance"] else "UNAVAILABLE",
                   warnings=payload.get("warnings"))
