"""XAUUSD (spot gold) adapter.

Gold is requested from the vendor as the ``XAU/USD`` symbol. It is never
approximated from a currency pair or a gold ETF. Without a key — or when the
vendor refuses the symbol — the adapter reports ``UNAVAILABLE``.
"""

from __future__ import annotations

import time
from typing import Any

from app.core.enums import DataStatus
from app.providers.base import CandleSeries, MarketDataProvider, Quote
from app.providers.twelvedata import TwelveDataProvider

SYMBOL = "XAUUSD"
NO_KEY_REASON = (
    "No spot-gold feed configured. XAUUSD requires TWELVE_DATA_API_KEY; gold is "
    "never derived from a currency pair."
)


class GoldProvider(MarketDataProvider):
    name = "gold"
    display_name = "Gold spot (XAUUSD)"
    requires_api_key = True
    realtime = False
    supplies_volume = False

    def __init__(self, upstream: TwelveDataProvider | None = None) -> None:
        self.upstream = upstream
        self.last_error: str | None = None
        self._failed_at: float | None = None

    @property
    def enabled(self) -> bool:
        return bool(self.upstream and self.upstream.enabled)

    @property
    def status(self) -> DataStatus:  # type: ignore[override]
        if not self.enabled:
            return DataStatus.UNAVAILABLE
        return DataStatus.UNAVAILABLE if self._failed_at else DataStatus.DELAYED

    def capabilities(self) -> dict[str, Any]:
        if not self.enabled:
            return {"timeframes": [], "native_timeframes": [], "aggregated_timeframes": [],
                    "symbols": [], "realtime": False, "volume": False}
        return {
            "timeframes": ["1m", "5m", "15m", "30m", "1h", "4h", "1D", "1W"],
            "native_timeframes": ["1m", "5m", "15m", "30m", "1h", "4h", "1D", "1W"],
            "aggregated_timeframes": [],
            "symbols": [SYMBOL],
            "realtime": False,
            "volume": False,
        }

    def get_symbols(self) -> list[str]:
        return [SYMBOL] if self.enabled else []

    def get_quote(self, symbol: str) -> Quote | None:
        if symbol != SYMBOL or not self.enabled:
            return None
        quote = self.upstream.get_quote(SYMBOL)
        self.last_error = self.upstream.last_error
        self._failed_at = None if quote is not None else time.monotonic()
        return quote

    def get_candles(self, symbol: str, timeframe: str, limit: int = 300) -> CandleSeries | None:
        if symbol != SYMBOL or not self.enabled:
            return None
        series = self.upstream.get_candles(SYMBOL, timeframe, limit)
        self.last_error = self.upstream.last_error
        return series

    def health_check(self) -> bool:
        return bool(self.enabled and self.upstream.health_check())

    def limitations(self) -> list[str]:
        if not self.enabled:
            return [NO_KEY_REASON]
        return ["Delayed on Twelve Data free tier; delay length UNKNOWN"]

    def unavailable_reason(self) -> str:
        if not self.enabled:
            return NO_KEY_REASON
        return self.last_error or "Spot-gold feed temporarily unavailable."
