"""Frankfurter (ECB daily reference rates) provider.

Honesty rules (ADR-0003 / API_SPEC §5):
* Status is always ``REFERENCE`` (daily) or ``HISTORICAL`` — never ``LIVE``.
* OHLC from a single-value source is ``flat`` (open=high=low=close) and carries
  an explicit warning; volume is always ``null``.
* Only native ``1D``; ``1W`` is aggregated from complete real ``1D`` candles and
  flagged ``is_aggregated=true, aggregated_from="1D"``.
* Network failure returns ``None`` (never raises across the boundary); the
  manager records the error and marks the provider ``UNAVAILABLE``.
"""

from __future__ import annotations

import logging
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.enums import DataStatus, FOREX_PAIRS, split_pair
from app.core.envelope import iso, utc_now_iso
from app.providers.base import (
    Candle, CandleSeries, MarketDataProvider, Provenance, Quote,
)

logger = logging.getLogger("fx_terminal.providers.frankfurter")

BASE_URL = "https://api.frankfurter.dev/v1"
LICENSE = "ECB reference rates — attribution required"
NOTE = "ECB daily reference rate, not a real-time quote"


def _utc_day(value: str) -> str:
    """Normalise an upstream calendar date to the API ISO-8601 UTC contract."""
    return f"{value}T00:00:00Z"


class FrankfurterProvider(MarketDataProvider):
    name = "frankfurter"
    display_name = "Frankfurter — ECB daily reference rates"
    requires_api_key = False
    status = DataStatus.REFERENCE
    realtime = False
    supplies_volume = False

    def __init__(self) -> None:
        self._settings = get_settings()
        self.last_error: str | None = None

    # ------------------------------------------------------------------ #
    def get_symbols(self) -> list[str]:
        return list(FOREX_PAIRS)

    def capabilities(self) -> dict[str, Any]:
        return {
            "timeframes": ["1D", "1W"],
            "native_timeframes": ["1D"],
            "aggregated_timeframes": ["1W"],
            "symbols": self.get_symbols(),
            "realtime": False,
            "volume": False,
        }

    def limitations(self) -> list[str]:
        return ["ECB working-day reference rates", "No intraday data", "No volume"]

    def license_note(self) -> str:
        return LICENSE

    # ------------------------------------------------------------------ #
    def _request(self, path: str, params: dict[str, str]) -> dict[str, Any] | None:
        url = f"{BASE_URL}{path}"
        timeout = self._settings.http_timeout
        retries = self._settings.http_retries
        for attempt in range(retries + 1):
            try:
                with httpx.Client(timeout=timeout) as client:
                    resp = client.get(url, params=params)
                resp.raise_for_status()
                self.last_error = None
                return resp.json()
            except Exception as exc:  # network / HTTP / parse failure
                self.last_error = f"{type(exc).__name__}: {exc}"
                logger.warning("frankfurter request failed (attempt %d): %s", attempt + 1, self.last_error)
                if attempt < retries:
                    time.sleep(0.2 * (2 ** attempt))
        return None

    @staticmethod
    def _pair_params(symbol: str) -> tuple[str, str] | None:
        parts = split_pair(symbol)
        return parts

    def _latest(self, symbol: str) -> Quote | None:
        parts = self._pair_params(symbol)
        if parts is None:
            return None
        base, quote = parts
        data = self._request("/latest", {"base": base, "symbols": quote})
        if not data or quote not in data.get("rates", {}):
            return None
        rate = float(data["rates"][quote])
        source_date = data.get("date")
        prov = Provenance(
            symbol=symbol, provider=self.name, timeframe="1D", price_type="mid",
            status=DataStatus.REFERENCE, is_simulated=False, is_aggregated=False,
            aggregated_from=None, source_timestamp=_utc_day(source_date),
            received_timestamp=utc_now_iso(), ohlc_construction="flat",
            license=LICENSE, note=NOTE,
        )
        return Quote(
            symbol=symbol, price=rate, bid=None, ask=None, mid=rate,
            change=None, change_pct=None, provider=self.name, timeframe="1D",
            price_type="mid", status=DataStatus.REFERENCE, is_simulated=False,
            is_aggregated=False, source_timestamp=_utc_day(source_date),
            received_timestamp=utc_now_iso(), note=NOTE, provenance=prov,
        )

    def get_quote(self, symbol: str) -> Quote | None:
        if symbol not in self.get_symbols():
            return None
        return self._latest(symbol)

    # ------------------------------------------------------------------ #
    def _timeseries(self, symbol: str, limit: int) -> list[Candle] | None:
        parts = self._pair_params(symbol)
        if parts is None:
            return None
        base, quote = parts
        end = datetime.now(timezone.utc).date()
        start = end - timedelta(days=int(limit * 1.8) + 40)
        path = f"/{start.isoformat()}..{end.isoformat()}"
        data = self._request(path, {"base": base, "symbols": quote})
        if not data or "rates" not in data:
            return None

        candles: list[Candle] = []
        for day, rates in sorted(data["rates"].items()):
            if quote not in rates or rates[quote] is None:
                continue
            rate = float(rates[quote])
            candles.append(Candle(t=_utc_day(day), o=rate, h=rate, l=rate, c=rate, v=None))
        if not candles:
            return None
        return candles[-limit:]

    @staticmethod
    def _aggregate_weekly(daily: list[Candle], now: datetime | None = None) -> list[Candle]:
        buckets: dict[tuple[int, int], list[Candle]] = {}
        for bar in daily:
            dt = datetime.fromisoformat(bar.t).replace(tzinfo=timezone.utc)
            key = (dt.isocalendar()[0], dt.isocalendar()[1])
            buckets.setdefault(key, []).append(bar)

        # A week is complete only after Sunday has ended (UTC). The current
        # Monday-Sunday bucket is deliberately excluded, not partially filled.
        now = now or datetime.now(timezone.utc)
        current = now.isocalendar()
        current_key = (current.year, current.week)
        weekly: list[Candle] = []
        for _key, bars in sorted(buckets.items()):
            if _key >= current_key:
                continue
            opens = [b.o for b in bars]
            highs = [b.h for b in bars]
            lows = [b.l for b in bars]
            closes = [b.c for b in bars]
            weekly.append(Candle(
                t=_utc_day(date.fromisocalendar(_key[0], _key[1], 1).isoformat()), o=opens[0], h=max(highs), l=min(lows), c=closes[-1], v=None,
            ))
        return weekly

    def get_candles(self, symbol: str, timeframe: str, limit: int = 300) -> CandleSeries | None:
        if symbol not in self.get_symbols():
            return None
        if timeframe not in ("1D", "1W"):
            return None

        daily = self._timeseries(symbol, limit if timeframe == "1D" else limit * 5)
        if daily is None:
            return None

        if timeframe == "1D":
            candles = daily
            prov = Provenance(
                symbol=symbol, provider=self.name, timeframe="1D", price_type="mid",
                status=DataStatus.REFERENCE, is_simulated=False, is_aggregated=False,
                aggregated_from=None, source_timestamp=candles[-1].t,
                received_timestamp=utc_now_iso(), ohlc_construction="flat",
                license=LICENSE, note=NOTE,
            )
        else:
            candles = self._aggregate_weekly(daily)[-limit:]
            if not candles:
                return None
            prov = Provenance(
                symbol=symbol, provider=self.name, timeframe="1W", price_type="mid",
                status=DataStatus.REFERENCE, is_simulated=False, is_aggregated=True,
                aggregated_from="1D", source_timestamp=candles[-1].t,
                received_timestamp=utc_now_iso(), ohlc_construction="flat",
                license=LICENSE,
                note="Weekly series aggregated from complete ECB 1D reference rates.",
            )

        return CandleSeries(symbol=symbol, timeframe=timeframe, candles=candles, provenance=prov)

    def health_check(self) -> bool:
        return self._request("/latest", {"base": "EUR", "symbols": "USD"}) is not None
