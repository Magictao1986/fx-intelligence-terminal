"""Deterministic simulated demo provider.

A fixed-seed geometric random walk over eight currency log-levels guarantees
cross-rate consistency by construction:

    EURUSD * USDJPY = exp(L_EUR - L_USD) * exp(L_USD - L_JPY) = exp(L_EUR - L_JPY) = EURJPY

Every output carries ``is_simulated=true`` / ``status=SIMULATED`` and never
enters a ``DATA_MODE=live`` response. Repeated calls return identical data.
"""

from __future__ import annotations

import math
import random
from datetime import datetime, timedelta, timezone

from app.core.enums import (
    ALL_TIMEFRAMES, CURRENCIES, CROSS_ASSET, DataStatus, FOREX_PAIRS, split_pair,
)
from app.core.envelope import iso, utc_now_iso
from app.providers.base import Candle, CandleSeries, MarketDataProvider, Provenance, Quote

TIMEFRAME_MINUTES: dict[str, int] = {
    "1m": 1, "5m": 5, "15m": 15, "30m": 30, "1h": 60,
    "4h": 240, "1D": 1440, "1W": 10080,
}

BARS_PER_SERIES = 1500


def _align_now(timeframe: str, now: datetime) -> datetime:
    """Floor ``now`` to the timeframe's boundary in UTC.

    * intraday / hourly: whole boundary (hourly at minute 0, 4h at 00:00/04:00/…);
    * 1D: current UTC date 00:00Z;
    * 1W: ISO Monday 00:00Z of the current week.
    """
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if timeframe == "1D":
        return midnight
    if timeframe == "1W":
        monday = midnight - timedelta(days=now.weekday())
        return monday
    minutes = TIMEFRAME_MINUTES[timeframe]
    total = now.hour * 60 + now.minute
    return midnight + timedelta(minutes=(total // minutes) * minutes)

# Initial log-levels anchored to realistic spot (USD log-level = 0).
_INITIAL_LOG: dict[str, float] = {
    "USD": 0.0,
    "EUR": math.log(1.08),
    "GBP": math.log(1.26),
    "JPY": -math.log(150.0),
    "CHF": -math.log(0.88),
    "CAD": -math.log(1.36),
    "AUD": math.log(0.66),
    "NZD": math.log(0.61),
}

_SIGMA = 0.0022
_WICK = 0.0012


class DemoProvider(MarketDataProvider):
    name = "demo"
    display_name = "Demo — deterministic simulated market"
    requires_api_key = False
    status = DataStatus.SIMULATED
    realtime = False
    supplies_volume = False

    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self._series_cache: dict[str, CandleSeries] = {}
        self._quote_cache: dict[str, Quote] = {}
        self._generated_cache: dict[str, dict[str, list[Candle]]] = {}

    # ------------------------------------------------------------------ #
    def get_symbols(self) -> list[str]:
        return FOREX_PAIRS + CROSS_ASSET

    def capabilities(self) -> dict:
        return {
            "timeframes": list(ALL_TIMEFRAMES),
            "native_timeframes": list(ALL_TIMEFRAMES),
            "aggregated_timeframes": [],
            "symbols": self.get_symbols(),
            "realtime": False,
            "volume": False,
        }

    def limitations(self) -> list[str]:
        return ["Deterministic simulated prices, not tradable quotes", "No real volume"]

    def license_note(self) -> str:
        return "Simulated data; no vendor license required"

    # ------------------------------------------------------------------ #
    def _currency_levels(self, rng: random.Random) -> dict[str, list[float]]:
        levels: dict[str, list[float]] = {c: [_INITIAL_LOG[c]] for c in CURRENCIES}
        for _ in range(1, BARS_PER_SERIES):
            for c in CURRENCIES:
                levels[c].append(levels[c][-1] + rng.gauss(0, _SIGMA))
        return levels

    def _generate_series(self, timeframe: str) -> dict[str, list[Candle]]:
        if timeframe in self._generated_cache:
            return self._generated_cache[timeframe]
        rng = random.Random(self.seed * 7919 + len(timeframe) * 131)
        levels = self._currency_levels(rng)
        minutes = TIMEFRAME_MINUTES[timeframe]
        now = _align_now(timeframe, datetime.now(timezone.utc).replace(microsecond=0))

        def pair_close(a: str, b: str, t: int) -> float:
            return math.exp(levels[a][t] - levels[b][t])

        candles_by_symbol: dict[str, list[Candle]] = {}

        for pair in FOREX_PAIRS:
            base, quote = split_pair(pair) or ("USD", "USD")
            closes = [pair_close(base, quote, t) for t in range(BARS_PER_SERIES)]
            bars: list[Candle] = []
            for t, close in enumerate(closes):
                open_ = closes[t - 1] if t > 0 else closes[0]
                wick = abs(rng.gauss(0, _WICK))
                high = max(open_, close) * (1 + wick)
                low = min(open_, close) * (1 - wick)
                ts = now - timedelta(minutes=minutes * (BARS_PER_SERIES - 1 - t))
                bars.append(Candle(
                    t=iso(ts), o=open_, h=high, l=low, c=close, v=None,
                ))
            candles_by_symbol[pair] = bars

        # Cross-asset simulated walks (SIMULATED, never presented as real).
        xau_rng = random.Random(self.seed * 31 + 7)
        xau = [2650.0]
        for _ in range(1, BARS_PER_SERIES):
            xau.append(xau[-1] * math.exp(xau_rng.gauss(0, _SIGMA * 1.4)))
        dxy_rng = random.Random(self.seed * 17 + 3)
        dxy = [104.0]
        for _ in range(1, BARS_PER_SERIES):
            dxy.append(dxy[-1] * math.exp(dxy_rng.gauss(0, _SIGMA)))

        for symbol, closes in (("XAUUSD", xau), ("DXY", dxy)):
            bars = []
            for t, close in enumerate(closes):
                open_ = closes[t - 1] if t > 0 else closes[0]
                wick = abs(xau_rng.gauss(0, _WICK)) if symbol == "XAUUSD" else abs(dxy_rng.gauss(0, _WICK))
                high = max(open_, close) * (1 + wick)
                low = min(open_, close) * (1 - wick)
                ts = now - timedelta(minutes=minutes * (BARS_PER_SERIES - 1 - t))
                bars.append(Candle(t=iso(ts), o=open_, h=high, l=low, c=close, v=None))
            candles_by_symbol[symbol] = bars

        self._generated_cache[timeframe] = candles_by_symbol
        return candles_by_symbol

    def get_candles(self, symbol: str, timeframe: str, limit: int = 300) -> CandleSeries | None:
        if symbol not in self.get_symbols() or timeframe not in ALL_TIMEFRAMES:
            return None
        cache_key = f"{symbol}:{timeframe}"
        if cache_key not in self._series_cache:
            generated = self._generate_series(timeframe)
            bars = generated.get(symbol)
            if bars is None:
                return None
            provenance = Provenance(
                symbol=symbol, provider=self.name, timeframe=timeframe,
                price_type="mid", status=DataStatus.SIMULATED, is_simulated=True,
                is_aggregated=False, aggregated_from=None,
                source_timestamp=bars[-1].t, received_timestamp=utc_now_iso(),
                ohlc_construction="random-walk", license=self.license_note(),
                note="Deterministic simulated prices — not real market data.",
            )
            self._series_cache[cache_key] = CandleSeries(
                symbol=symbol, timeframe=timeframe, candles=bars, provenance=provenance,
            )
        series = self._series_cache[cache_key]
        if limit >= len(series.candles):
            return series
        return CandleSeries(
            symbol=series.symbol, timeframe=series.timeframe,
            candles=series.candles[-limit:], provenance=series.provenance,
        )

    def _build_quote(self, symbol: str) -> Quote | None:
        series = self.get_candles(symbol, "1D", 2)
        if series is None or len(series.candles) < 2:
            return None
        prev, last = series.candles[-2], series.candles[-1]
        change = last.c - prev.c
        change_pct = (change / prev.c * 100.0) if prev.c else None
        prov = Provenance(
            symbol=symbol, provider=self.name, timeframe="1D", price_type="mid",
            status=DataStatus.SIMULATED, is_simulated=True, is_aggregated=False,
            aggregated_from=None, source_timestamp=last.t,
            received_timestamp=utc_now_iso(), ohlc_construction="random-walk",
            license=self.license_note(),
            note="Deterministic simulated prices — not real market data.",
        )
        return Quote(
            symbol=symbol, price=last.c, bid=None, ask=None, mid=last.c,
            change=change, change_pct=change_pct, provider=self.name, timeframe="1D",
            price_type="mid", status=DataStatus.SIMULATED, is_simulated=True,
            is_aggregated=False, source_timestamp=last.t,
            received_timestamp=utc_now_iso(), note=prov.note, provenance=prov,
        )

    def get_quote(self, symbol: str) -> Quote | None:
        if symbol not in self.get_symbols():
            return None
        if symbol not in self._quote_cache:
            self._quote_cache[symbol] = self._build_quote(symbol)
        return self._quote_cache[symbol]

    def health_check(self) -> bool:
        return True
