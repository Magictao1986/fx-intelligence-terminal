"""Watchlist CRUD over SQLite."""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.envelope import iso
from app.core.errors import ConflictError, InvalidSymbolError, NotFoundError
from app.db.models import Instrument, Watchlist, WatchlistItem

logger = logging.getLogger("fx_terminal.watchlist")


class WatchlistService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def _default(self) -> Watchlist:
        wl = self.session.scalar(select(Watchlist).where(Watchlist.is_default.is_(True)))
        if wl is None:
            wl = Watchlist(name="Default", is_default=True,
                           created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc))
            self.session.add(wl)
            self.session.commit()
        return wl

    @staticmethod
    def _serialize(wl: Watchlist) -> dict:
        return {
            "id": wl.id,
            "name": wl.name,
            "items": [
                {"symbol": item.symbol, "sort_order": item.sort_order,
                 "added_at": iso(item.added_at)}
                for item in sorted(wl.items, key=lambda i: i.sort_order)
            ],
        }

    def get(self) -> dict:
        return self._serialize(self._default())

    def _require_instrument(self, symbol: str) -> None:
        if self.session.get(Instrument, symbol) is None:
            raise InvalidSymbolError(f"unknown symbol {symbol}", detail={"symbol": symbol})

    def add(self, symbol: str) -> dict:
        self._require_instrument(symbol)
        wl = self._default()
        existing = next((i for i in wl.items if i.symbol == symbol), None)
        if existing is not None:
            raise ConflictError(f"{symbol} is already in the watchlist", detail={"symbol": symbol})
        next_order = max((i.sort_order for i in wl.items), default=-1) + 1
        wl.items.append(WatchlistItem(
            symbol=symbol, sort_order=next_order, added_at=datetime.now(timezone.utc)))
        wl.updated_at = datetime.now(timezone.utc)
        self.session.commit()
        return self._serialize(wl)

    def remove(self, symbol: str) -> dict:
        wl = self._default()
        item = next((i for i in wl.items if i.symbol == symbol), None)
        if item is None:
            raise NotFoundError(f"{symbol} is not in the watchlist", detail={"symbol": symbol})
        self.session.delete(item)
        wl.updated_at = datetime.now(timezone.utc)
        self.session.commit()
        return {"deleted": True}

    def reorder(self, symbols: list[str]) -> dict:
        wl = self._default()
        current = {i.symbol: i for i in wl.items}
        for symbol in symbols:
            if symbol not in current:
                raise InvalidSymbolError(f"unknown symbol {symbol}", detail={"symbol": symbol})
        requested = list(dict.fromkeys(symbols))
        # Move the requested symbols first; retain omitted symbols at the end.
        ordered = requested + [i.symbol for i in sorted(wl.items, key=lambda i: i.sort_order)
                               if i.symbol not in requested]
        for order, symbol in enumerate(ordered):
            current[symbol].sort_order = order
        wl.updated_at = datetime.now(timezone.utc)
        self.session.commit()
        return self._serialize(wl)
