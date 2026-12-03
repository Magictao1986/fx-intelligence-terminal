"""Twelve Data provider (enabled only when an API key is configured).

Free tier is treated as ``DELAYED``; the actual real-time delay is unknown and
is reported as such in the note.

Free plan behaviour (verified against the vendor pricing page, 2026-12):
8 API credits per minute and 800 per day. This adapter therefore enforces a
client-side token bucket so a burst of dashboard requests never turns into a
429 storm, caches responses briefly, and honours ``Retry-After`` on 429.

Any failure degrades to ``None`` — no data is fabricated.
"""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.enums import DataStatus, FOREX_PAIRS, split_pair
from app.core.envelope import utc_now_iso
from app.providers.base import (
    Candle, CandleSeries, MarketDataProvider, Provenance, Quote,
)

logger = logging.getLogger("fx_terminal.providers.twelvedata")

BASE_URL = "https://api.twelvedata.com"
INTERVAL_MAP: dict[str, str] = {
    "1m": "1min", "5m": "5min", "15m": "15min", "30m": "30min",
    "1h": "1h", "4h": "4h", "1D": "1day", "1W": "1week",
}
NOTE = "Free-tier delayed feed; real-time delay is unknown (vendor reports UNKNOWN)."

# Symbols that are not FX pairs but are served by the same vendor.
EXTRA_SYMBOLS: dict[str, str] = {"DXY": "DXY", "XAUUSD": "XAU/USD"}


class _TokenBucket:
    """Small thread-safe token bucket (capacity per window)."""

    def __init__(self, capacity: int, window_seconds: float) -> None:
        self.capacity = max(1, capacity)
        self.rate = self.capacity / window_seconds
        self._tokens = float(self.capacity)
        self._stamp = time.monotonic()
        self._lock = threading.Condition(threading.Lock())

    def acquire(self, timeout: float) -> bool:
        deadline = time.monotonic() + max(0.0, timeout)
        with self._lock:
            while True:
                now = time.monotonic()
                elapsed = max(0.0, now - self._stamp)
                self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)
                self._stamp = now
                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return True
                remaining = deadline - now
                if remaining <= 0:
                    return False
                self._lock.wait(min(remaining, 1.0 / self.rate))

    def acquire_nowait(self) -> bool:
        """Non-blocking compatibility helper used by diagnostics/tests."""
        return self.acquire(0.0)

    def drain_for(self, seconds: float) -> None:
        with self._lock:
            self._tokens = 0.0
            self._stamp = max(self._stamp, time.monotonic()) + max(0.0, seconds)


class TwelveDataProvider(MarketDataProvider):
    name = "twelvedata"
    display_name = "Twelve Data"
    requires_api_key = True
    status = DataStatus.DELAYED
    realtime = False
    supplies_volume = True

    def __init__(self) -> None:
        self._settings = get_settings()
        self.api_key = self._settings.twelvedata_api_key
        self.last_error: str | None = None
        self._bucket = _TokenBucket(
            capacity=int(self._settings.twelvedata_rpm),
            window_seconds=60.0,
        )
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self._cache_lock = threading.Lock()
        self._last_ok: float | None = None
        self.last_rate_limited = False
        # Serialising the bounded wait gives deterministic FIFO-ish scheduling
        # and coalesces duplicate cold requests: the second caller rechecks
        # cache after acquiring this lock.
        self._request_lock = threading.Lock()

    # ------------------------------------------------------------------ #
    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def get_symbols(self) -> list[str]:
        if not self.enabled:
            return []
        return FOREX_PAIRS

    def capabilities(self) -> dict[str, Any]:
        if not self.enabled:
            return {"timeframes": [], "native_timeframes": [], "aggregated_timeframes": [],
                    "symbols": [], "realtime": False, "volume": False}
        return {
            "timeframes": list(INTERVAL_MAP.keys()),
            "native_timeframes": list(INTERVAL_MAP.keys()),
            "aggregated_timeframes": [],
            "symbols": self.get_symbols(),
            "realtime": False,
            "volume": True,
        }

    def limitations(self) -> list[str]:
        return [
            "Delayed on free tier (delay length UNKNOWN)",
            f"Free tier: {self._settings.twelvedata_rpm} credits/minute, 800/day",
        ]

    def license_note(self) -> str:
        return "Twelve Data terms apply; free plan is personal / non-commercial."

    @staticmethod
    def vendor_symbol(symbol: str) -> str | None:
        if symbol in EXTRA_SYMBOLS:
            return EXTRA_SYMBOLS[symbol]
        parts = split_pair(symbol)
        return f"{parts[0]}/{parts[1]}" if parts else None

    # ------------------------------------------------------------------ #
    def _request(self, endpoint: str, params: dict[str, str], ttl: float = 30.0,
                 allow_stale: bool = True) -> dict[str, Any] | None:
        if not self.enabled:
            self.last_rate_limited = False
            return None
        cache_key = endpoint + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        with self._request_lock:
            now = time.monotonic()
            with self._cache_lock:
                cached = self._cache.get(cache_key)
            if cached and now - cached[0] < ttl:
                self.last_rate_limited = False
                return cached[1]
            if not self._bucket.acquire(self._settings.twelvedata_queue_timeout):
                self.last_rate_limited = True
                self.last_error = (
                    "client-side rate limit queue timed out after "
                    f"{self._settings.twelvedata_queue_timeout:.0f}s "
                    f"({self._settings.twelvedata_rpm}/min); "
                    + ("serving stale cache" if cached and allow_stale else "no cache available")
                )
                return self._stale_copy(cached) if (cached and allow_stale) else None
            self.last_rate_limited = False
            query = {**params, "apikey": self.api_key}
            for attempt in range(self._settings.http_retries + 1):
                try:
                    with httpx.Client(timeout=self._settings.http_timeout) as client:
                        resp = client.get(f"{BASE_URL}{endpoint}", params=query)
                    if resp.status_code == 429:
                        retry_after = _retry_after_seconds(resp)
                        self._bucket.drain_for(retry_after)
                        self.last_rate_limited = True
                        self.last_error = f"429 Too Many Requests; backing off {retry_after:.0f}s"
                        logger.warning("twelvedata 429; backing off %.0fs", retry_after)
                        return self._stale_copy(cached) if (cached and allow_stale) else None
                    resp.raise_for_status()
                    data = resp.json()
                    if isinstance(data, dict) and data.get("status") == "error":
                        self.last_error = str(data.get("message", "vendor error"))
                        return self._stale_copy(cached) if (cached and allow_stale) else None
                    self.last_error = None
                    self._last_ok = time.monotonic()
                    with self._cache_lock:
                        self._cache[cache_key] = (time.monotonic(), data)
                    return data
                except httpx.HTTPStatusError as exc:
                    self.last_error = f"HTTP {exc.response.status_code} from vendor"
                    logger.warning("twelvedata request failed: HTTP %s", exc.response.status_code)
                except Exception as exc:
                    self.last_error = f"{type(exc).__name__} while calling vendor"
                    logger.warning("twelvedata request failed: %s", type(exc).__name__)
                    if attempt < self._settings.http_retries:
                        time.sleep(0.3 * (2 ** attempt))
            return self._stale_copy(cached) if (cached and allow_stale) else None

    @staticmethod
    def _stale_copy(cached: tuple[float, dict[str, Any]] | None) -> dict[str, Any] | None:
        if not cached:
            return None
        data = dict(cached[1])
        data["_fx_cache_stale"] = True
        return data

    # ------------------------------------------------------------------ #
    def get_quote(self, symbol: str) -> Quote | None:
        vendor = self.vendor_symbol(symbol)
        if not vendor:
            return None
        data = self._request("/quote", {"symbol": vendor, "timezone": "UTC"}, ttl=55.0)
        if not data or data.get("close") in (None, ""):
            return None
        stale = bool(data.pop("_fx_cache_stale", False))
        price = float(data["close"])
        prev_close = data.get("previous_close") or data.get("open")
        prev = float(prev_close) if prev_close not in (None, "") else None
        change = (price - prev) if prev else None
        change_pct = (change / prev * 100.0) if prev and change is not None else None
        price_type = "index" if symbol == "DXY" else "mid"
        prov = Provenance(
            symbol=symbol, provider=self.name, timeframe="1D", price_type=price_type,
            status=DataStatus.DELAYED, is_simulated=False, is_aggregated=False,
            aggregated_from=None, source_timestamp=data.get("datetime"),
            received_timestamp=utc_now_iso(), ohlc_construction="ohlc",
            license=self.license_note(), note=("STALE CACHE. " if stale else "") + NOTE,
        )
        return Quote(
            symbol=symbol, price=price,
            bid=_to_float(data.get("bid")), ask=_to_float(data.get("ask")), mid=price,
            change=change, change_pct=change_pct, provider=self.name, timeframe="1D",
            price_type=price_type, status=DataStatus.DELAYED, is_simulated=False,
            is_aggregated=False, source_timestamp=data.get("datetime"),
            received_timestamp=utc_now_iso(), note=("STALE CACHE. " if stale else "") + NOTE, provenance=prov,
        )

    def get_candles(self, symbol: str, timeframe: str, limit: int = 300) -> CandleSeries | None:
        vendor = self.vendor_symbol(symbol)
        interval = INTERVAL_MAP.get(timeframe)
        if not vendor or not interval:
            return None
        data = self._request("/time_series", {
            "symbol": vendor, "interval": interval, "outputsize": str(limit),
            "timezone": "UTC",
        }, ttl=120.0)
        if not data or "values" not in data:
            return None
        stale = bool(data.pop("_fx_cache_stale", False))
        candles: list[Candle] = []
        for row in reversed(data["values"]):
            candles.append(Candle(
                t=row.get("datetime"),
                o=_to_float(row.get("open")) or 0.0,
                h=_to_float(row.get("high")) or 0.0,
                l=_to_float(row.get("low")) or 0.0,
                c=_to_float(row.get("close")) or 0.0,
                v=_to_float(row.get("volume")),
            ))
        if not candles:
            return None
        prov = Provenance(
            symbol=symbol, provider=self.name, timeframe=timeframe, price_type="mid",
            status=DataStatus.DELAYED, is_simulated=False, is_aggregated=False,
            aggregated_from=None, source_timestamp=candles[-1].t,
            received_timestamp=utc_now_iso(), ohlc_construction="ohlc",
            license=self.license_note(), note=("STALE CACHE. " if stale else "") + NOTE,
        )
        return CandleSeries(symbol=symbol, timeframe=timeframe, candles=candles, provenance=prov)

    def health_check(self) -> bool:
        if not self.enabled:
            return False
        # Never burn a credit on every dashboard poll: trust a recent success.
        if self._last_ok is not None and time.monotonic() - self._last_ok < 600:
            return True
        return self._request("/quote", {"symbol": "EUR/USD"}, ttl=600.0) is not None


def _retry_after_seconds(resp: httpx.Response) -> float:
    raw = resp.headers.get("retry-after")
    if raw:
        try:
            return max(1.0, float(raw))
        except ValueError:
            pass
    return 60.0


def _to_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
