"""Idempotent database seed: instruments, default watchlist, default workspaces."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import CROSS_ASSET, FOREX_PAIRS, RESERVED_SYMBOLS, split_pair
from app.db.models import Instrument, SystemSetting, Watchlist, WatchlistItem, Workspace

logger = logging.getLogger("fx_terminal.seed")

DEFAULT_WATCHLIST_SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "EURJPY", "GBPJPY", "XAUUSD"]

_DEFAULT_TERMINAL_LAYOUT = {
    "widgets": [
        {"id": "w_strength", "type": "strength", "x": 0, "y": 0, "w": 4, "h": 6, "props": {}},
        {"id": "w_chart", "type": "chart", "x": 4, "y": 0, "w": 8, "h": 6, "props": {}},
        {"id": "w_watchlist", "type": "watchlist", "x": 0, "y": 6, "w": 4, "h": 6, "props": {}},
    ]
}

_DEFAULT_MODERN_LAYOUT = {
    "widgets": [
        {"id": "w_gauge", "type": "strength", "x": 0, "y": 0, "w": 6, "h": 4, "props": {}},
        {"id": "w_cards", "type": "quotes", "x": 6, "y": 0, "w": 6, "h": 4, "props": {}},
    ]
}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def seed_instruments(session: Session) -> None:
    existing = {row.symbol for row in session.scalars(select(Instrument)).all()}
    order = 0

    for pair in FOREX_PAIRS:
        if pair in existing:
            continue
        base, quote = split_pair(pair) or (None, None)
        session.add(Instrument(
            symbol=pair, kind="forex", base=base, quote=quote,
            display_name=f"{base}/{quote}", enabled=True, canonical=True,
            sort_order=order, created_at=_now(),
        ))
        order += 1

    cross_meta = {
        "DXY": ("index", None, None, "US Dollar Index (DXY)"),
        "XAUUSD": ("metal", "XAU", "USD", "Gold / US Dollar"),
    }
    for symbol in CROSS_ASSET:
        if symbol in existing:
            continue
        kind, base, quote, name = cross_meta[symbol]
        session.add(Instrument(
            symbol=symbol, kind=kind, base=base, quote=quote, display_name=name,
            enabled=True, canonical=True, sort_order=order, created_at=_now(),
        ))
        order += 1

    for symbol in RESERVED_SYMBOLS:
        if symbol in existing:
            continue
        session.add(Instrument(
            symbol=symbol, kind="extended", base=None, quote=None,
            display_name=symbol, enabled=False, canonical=False,
            sort_order=order, created_at=_now(),
        ))
        order += 1


def _defaults_initialized(session: Session) -> bool:
    return session.get(SystemSetting, "seed.defaults.v1") is not None


def _mark_defaults_initialized(session: Session) -> None:
    session.merge(SystemSetting(key="seed.defaults.v1", value_json={"initialized": True}, updated_at=_now()))


def seed_watchlist(session: Session) -> None:
    if _defaults_initialized(session):
        return
    default_wl = session.scalars(select(Watchlist).where(Watchlist.is_default.is_(True))).first()
    if default_wl is None:
        default_wl = Watchlist(name="Default", is_default=True, created_at=_now(), updated_at=_now())
        session.add(default_wl)
        session.flush()

    existing_items = {item.symbol for item in default_wl.items}
    for idx, symbol in enumerate(DEFAULT_WATCHLIST_SYMBOLS):
        if symbol in existing_items:
            continue
        session.add(WatchlistItem(
            watchlist_id=default_wl.id, symbol=symbol, sort_order=idx, added_at=_now(),
        ))


def seed_workspaces(session: Session) -> None:
    if _defaults_initialized(session):
        return
    defaults = [
        ("ws_default_terminal", "Professional Terminal", "terminal", _DEFAULT_TERMINAL_LAYOUT, True),
        ("ws_default_modern", "Modern Dashboard", "modern", _DEFAULT_MODERN_LAYOUT, False),
    ]
    existing = {row.id for row in session.scalars(select(Workspace)).all()}
    for ws_id, name, mode, layout, is_default in defaults:
        if ws_id in existing:
            continue
        session.add(Workspace(
            id=ws_id, name=name, layout_mode=mode, layout_json=layout,
            is_default=is_default, created_at=_now(), updated_at=_now(),
        ))


def run_seed(session: Session) -> None:
    seed_instruments(session)
    seed_watchlist(session)
    seed_workspaces(session)
    _mark_defaults_initialized(session)
    session.commit()
    logger.info("database seed complete")
