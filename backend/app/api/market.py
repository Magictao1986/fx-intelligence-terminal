"""Market data REST endpoints: instruments, symbols, quotes, candles."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.envelope import success, status_from_items
from app.core.errors import InvalidSymbolError, ProviderUnavailableError, UnsupportedTimeframeError
from app.db.models import Instrument
from app.services.quote_service import QuoteService
from app.services.state import get_manager
from app.api.deps import get_session

router = APIRouter(prefix="/api/v1", tags=["market"])


def _check_symbol(session: Session, symbol: str) -> None:
    if session.get(Instrument, symbol) is None:
        raise InvalidSymbolError(f"unknown symbol {symbol}", detail={"symbol": symbol})


def _check_timeframe(symbol: str, timeframe: str) -> dict:
    matrix = get_manager().capability_matrix()
    entry = matrix.get(symbol)
    if entry is None or timeframe not in entry["timeframes"]:
        supported = entry["timeframes"] if entry else []
        raise UnsupportedTimeframeError(
            f"timeframe '{timeframe}' is not available for {symbol}",
            detail={"symbol": symbol, "timeframe": timeframe, "supported": supported},
        )
    return entry


@router.get("/market/instruments")
def instruments(session: Session = Depends(get_session)):
    rows = session.scalars(select(Instrument).order_by(Instrument.sort_order)).all()
    data = [{
        "symbol": r.symbol, "kind": r.kind, "base": r.base, "quote": r.quote,
        "display_name": r.display_name, "enabled": r.enabled, "canonical": r.canonical,
    } for r in rows]
    matrix = get_manager().capability_matrix()
    return success(data, provider="mixed", extra_meta={"capabilities": matrix})


@router.get("/market/symbols")
def symbols(session: Session = Depends(get_session)):
    svc = QuoteService(session)
    return success(svc.list_symbols(enabled_only=True), provider="mixed")


@router.get("/market/quote")
def quote(symbol: str = Query(...), session: Session = Depends(get_session)):
    _check_symbol(session, symbol)
    svc = QuoteService(session)
    q = svc.get_quote(symbol)
    return success(q.to_dict(), provider=q.provider, status=q.status)


@router.get("/market/quotes")
def quotes(symbols: str | None = Query(None), session: Session = Depends(get_session)):
    svc = QuoteService(session)
    parsed = [s.strip() for s in (symbols or "").split(",") if s.strip()]
    if not parsed:
        parsed = svc.default_symbols()
    unknown = [s for s in parsed if not svc.symbol_exists(s)]
    if unknown:
        raise InvalidSymbolError(f"unknown symbol(s): {', '.join(unknown)}",
                                 detail={"symbols": unknown})
    items, warnings = svc.get_quotes(parsed)
    payload = [q.to_dict() for q in items]
    status, counts = status_from_items(payload)
    return success(payload, provider="mixed", status=status, warnings=warnings,
                   status_counts=counts)


@router.get("/market/candles")
def candles(
    symbol: str = Query(...),
    timeframe: str = Query("1D"),
    limit: int = Query(300, ge=1, le=2000),
    session: Session = Depends(get_session),
):
    _check_symbol(session, symbol)
    _check_timeframe(symbol, timeframe)
    series = get_manager().get_candles(symbol, timeframe, limit)
    if series is None:
        raise ProviderUnavailableError(f"no candles available for {symbol} {timeframe}",
                                      detail={"symbol": symbol, "timeframe": timeframe})
    return success(series.to_dict(), provider=series.provenance.provider,
                   status=series.provenance.status)
