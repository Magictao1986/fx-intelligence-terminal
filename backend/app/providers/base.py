"""Provider abstraction and normalized domain objects (ADR-0003).

Every upstream feed is normalised into :class:`Quote` / :class:`CandleSeries`
objects carrying full :class:`Provenance`. Providers never raise across the
boundary: a failing call returns ``None`` and the manager records the error.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.core.enums import DataStatus
from app.core.envelope import iso, utc_now_iso


@dataclass
class Provenance:
    symbol: str
    provider: str
    timeframe: str
    price_type: str = "mid"
    status: DataStatus = DataStatus.UNAVAILABLE
    is_simulated: bool = False
    is_aggregated: bool = False
    aggregated_from: str | None = None
    source_timestamp: str | None = None
    received_timestamp: str | None = field(default_factory=utc_now_iso)
    ohlc_construction: str | None = None
    license: str | None = None
    note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "provider": self.provider,
            "timeframe": self.timeframe,
            "price_type": self.price_type,
            "status": self.status.value if isinstance(self.status, DataStatus) else self.status,
            "is_simulated": self.is_simulated,
            "is_aggregated": self.is_aggregated,
            "aggregated_from": self.aggregated_from,
            "source_timestamp": self.source_timestamp,
            "received_timestamp": self.received_timestamp,
            "ohlc_construction": self.ohlc_construction,
            "license": self.license,
            "note": self.note,
        }


@dataclass
class Quote:
    symbol: str
    price: float | None
    bid: float | None
    ask: float | None
    mid: float | None
    change: float | None
    change_pct: float | None
    provider: str
    timeframe: str
    price_type: str
    status: DataStatus
    is_simulated: bool
    is_aggregated: bool
    source_timestamp: str | None
    received_timestamp: str
    note: str | None
    provenance: Provenance

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "price": self.price,
            "bid": self.bid,
            "ask": self.ask,
            "mid": self.mid,
            "change": self.change,
            "change_pct": self.change_pct,
            "provider": self.provider,
            "timeframe": self.timeframe,
            "price_type": self.price_type,
            "status": self.status.value if isinstance(self.status, DataStatus) else self.status,
            "is_simulated": self.is_simulated,
            "is_aggregated": self.is_aggregated,
            "source_timestamp": self.source_timestamp,
            "received_timestamp": self.received_timestamp,
            "note": self.note,
        }


@dataclass
class Candle:
    t: str
    o: float
    h: float
    l: float
    c: float
    v: float | None


@dataclass
class CandleSeries:
    symbol: str
    timeframe: str
    candles: list[Candle]
    provenance: Provenance

    def to_dict(self) -> dict[str, Any]:
        return {
            "symbol": self.symbol,
            "timeframe": self.timeframe,
            "count": len(self.candles),
            "candles": [
                {"t": c.t, "o": c.o, "h": c.h, "l": c.l, "c": c.c, "v": c.v}
                for c in self.candles
            ],
            "provenance": self.provenance.to_dict(),
        }


class MarketDataProvider(ABC):
    """Abstract market-data provider."""

    name: str = "base"
    display_name: str = "Base provider"
    requires_api_key: bool = False
    status: DataStatus = DataStatus.UNAVAILABLE
    realtime: bool = False
    supplies_volume: bool = False

    @abstractmethod
    def capabilities(self) -> dict[str, Any]:
        """Capability matrix fragment: timeframes, native/aggregated, symbols, ..."""

    @abstractmethod
    def get_symbols(self) -> list[str]:
        ...

    @abstractmethod
    def get_quote(self, symbol: str) -> Quote | None:
        ...

    def get_quotes(self, symbols: list[str]) -> list[Quote]:
        quotes: list[Quote] = []
        for symbol in symbols:
            q = self.get_quote(symbol)
            if q is not None:
                quotes.append(q)
        return quotes

    @abstractmethod
    def get_candles(self, symbol: str, timeframe: str, limit: int = 300) -> CandleSeries | None:
        ...

    @abstractmethod
    def health_check(self) -> bool:
        ...

    def limitations(self) -> list[str]:
        return []

    def license_note(self) -> str | None:
        return None
