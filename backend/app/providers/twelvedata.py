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

import json
import logging
import os
import threading
import time
from collections import deque
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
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


class _RateLimiter:
    """Strict sliding-window limiter: at most ``limit`` calls per window.

    A token bucket refilled continuously would allow ``limit`` calls at t=0
    and another one every ``window/limit`` seconds, i.e. more than ``limit``
    calls inside the same wall-clock minute. The vendor quota is per minute,
    so a sliding window of request timestamps is used instead: the (limit+1)th
    call cannot start before the oldest of the last ``limit`` calls leaves the
    window.

    ``Retry-After`` blocking is kept in a separate ``_blocked_until`` stamp so
    a subsequent ``acquire`` cannot silently shorten it (the previous
    implementation reused the bucket stamp and wiped the cooldown).
    """

    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] | None = None,
        sleeper: Callable[[float], None] | None = None,
    ) -> None:
        self.limit = max(1, int(limit))
        self.window_seconds = float(window_seconds)
        self._clock = clock or time.monotonic
        self._sleeper = sleeper
        self._events: deque[float] = deque()
        self._blocked_until: float | None = None
        self._cond = threading.Condition(threading.Lock())

    def _purge(self, now: float) -> None:
        cutoff = now - self.window_seconds
        while self._events and self._events[0] <= cutoff:
            self._events.popleft()

    def _sleep(self, seconds: float) -> None:
        if self._sleeper is not None:
            self._sleeper(seconds)
        else:
            self._cond.wait(seconds)

    def acquire(self, timeout: float) -> bool:
        deadline = self._clock() + max(0.0, timeout)
        with self._cond:
            while True:
                now = self._clock()
                self._purge(now)
                blocked = self._blocked_until
                if blocked is not None and now < blocked:
                    wait = blocked - now
                elif len(self._events) < self.limit:
                    self._events.append(now)
                    return True
                else:
                    wait = self._events[0] + self.window_seconds - now
                remaining = deadline - now
                if remaining <= 0:
                    return False
                self._sleep(min(max(wait, 0.001), remaining))

    def acquire_nowait(self) -> bool:
        """Non-blocking compatibility helper used by diagnostics/tests."""
        return self.acquire(0.0)

    def block_for(self, seconds: float) -> None:
        """Honour a vendor ``Retry-After``: no call may start before it elapses."""
        with self._cond:
            until = self._clock() + max(0.0, seconds)
            self._blocked_until = max(self._blocked_until or until, until)
            self._cond.notify_all()

    @property
    def blocked_for(self) -> float:
        with self._cond:
            if self._blocked_until is None:
                return 0.0
            return max(0.0, self._blocked_until - self._clock())


class _DailyBudget:
    """Persistent UTC-day credit counter.

    Twelve Data's free plan allows 800 credits per day. Without a local
    counter the only enforcement is the vendor rejecting us, so a page load
    could burn the whole day before any error was visible. Every upstream call
    is charged one credit (the conservative assumption for endpoints whose
    real cost is unknown); cache hits and stale replays are free.
    """

    def __init__(self, limit: int, path: str | Path, clock: Callable[[], datetime] | None = None) -> None:
        self.limit = max(1, int(limit))
        self.path = Path(path)
        self._clock = clock or (lambda: datetime.now(timezone.utc))
        self._lock = threading.Lock()
        self._day = self._today()
        self._used = 0
        self._load()

    def _today(self) -> str:
        return self._clock().astimezone(timezone.utc).date().isoformat()

    def _load(self) -> None:
        try:
            raw = json.loads(self.path.read_text("utf-8"))
        except (OSError, ValueError):
            raw = {}
        day = raw.get("day") if isinstance(raw, dict) else None
        if day == self._day:
            try:
                self._used = max(0, int(raw.get("used", 0)))
            except (TypeError, ValueError):
                self._used = 0

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps({"day": self._day, "used": self._used}), "utf-8")
            os.replace(tmp, self.path)
        except OSError:  # a read-only data dir must not break market data
            logger.warning("twelvedata budget file not writable: %s", self.path)

    def _roll(self) -> None:
        today = self._today()
        if today != self._day:
            self._day, self._used = today, 0
            self._save()

    @property
    def used(self) -> int:
        with self._lock:
            self._roll()
            return self._used

    @property
    def remaining(self) -> int:
        with self._lock:
            self._roll()
            return max(0, self.limit - self._used)

    def can_spend(self, credits: int = 1) -> bool:
        with self._lock:
            self._roll()
            return self._used + credits <= self.limit

    def spend(self, credits: int = 1) -> None:
        with self._lock:
            self._roll()
            self._used += max(0, credits)
            self._save()

    def status(self) -> dict[str, Any]:
        with self._lock:
            self._roll()
            return {"day": self._day, "limit": self.limit, "used": self._used,
                    "remaining": max(0, self.limit - self._used)}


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
        self._limiter = _RateLimiter(
            limit=int(self._settings.twelvedata_rpm),
            window_seconds=60.0,
        )
        self._budget = _DailyBudget(
            limit=self._settings.twelvedata_daily_limit,
            path=self._settings.twelvedata_budget_file,
        )
        self._cache: dict[str, tuple[float, dict[str, Any]]] = {}
        self._cache_lock = threading.Lock()
        self._last_ok: float | None = None
        self.last_rate_limited = False
        self.last_budget_exhausted = False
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
            f"Free tier: {self._settings.twelvedata_rpm} credits/minute, "
            f"{self._settings.twelvedata_daily_limit}/day",
            "Local daily budget is enforced before the vendor rejects the call",
        ]

    def budget_status(self) -> dict[str, Any]:
        """Local credit accounting, surfaced in provider status for the UI."""
        return self._budget.status()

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
            self.last_budget_exhausted = False
            return None
        cache_key = endpoint + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        with self._request_lock:
            now = time.monotonic()
            with self._cache_lock:
                cached = self._cache.get(cache_key)
            if cached and now - cached[0] < ttl:
                self.last_rate_limited = False
                self.last_budget_exhausted = False
                return cached[1]
            # Budget peek happens before waiting for a rate slot so an
            # exhausted day fails fast instead of queueing for 4 minutes; it is
            # safe because this whole branch is serialised by _request_lock.
            if not self._budget.can_spend(1):
                status = self._budget.status()
                self.last_rate_limited = False
                self.last_budget_exhausted = True
                self.last_error = (
                    f"local daily budget exhausted ({status['used']}/{status['limit']} "
                    f"credits used on {status['day']} UTC); no upstream request sent"
                )
                return self._stale_copy(cached) if (cached and allow_stale) else None
            if not self._limiter.acquire(self._settings.twelvedata_queue_timeout):
                self.last_rate_limited = True
                self.last_budget_exhausted = False
                self.last_error = (
                    "client-side rate limit queue timed out after "
                    f"{self._settings.twelvedata_queue_timeout:.0f}s "
                    f"({self._settings.twelvedata_rpm}/min); "
                    + ("serving stale cache" if cached and allow_stale else "no cache available")
                )
                return self._stale_copy(cached) if (cached and allow_stale) else None
            self._budget.spend(1)
            self.last_rate_limited = False
            self.last_budget_exhausted = False
            query = {**params, "apikey": self.api_key}
            for attempt in range(self._settings.http_retries + 1):
                try:
                    with httpx.Client(timeout=self._settings.http_timeout) as client:
                        resp = client.get(f"{BASE_URL}{endpoint}", params=query)
                    if resp.status_code == 429:
                        retry_after = _retry_after_seconds(resp)
                        self._limiter.block_for(retry_after)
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
