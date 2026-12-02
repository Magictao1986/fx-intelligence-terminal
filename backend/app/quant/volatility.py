"""Per-symbol volatility blocks: ATR, historical volatility, percentile, rank.

All statistics are trailing only (no centred windows, no look-ahead).
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from .common import annualization_factor, iso_z

#: Symbols with fewer bars than this are omitted from the cross-section.
MIN_BARS = 30
#: HV history shorter than this yields a ``None`` percentile (never fabricated).
MIN_HV_HISTORY = 60
#: ATR period (Wilder).
ATR_PERIOD = 14


def _true_range(high: np.ndarray, low: np.ndarray, close: np.ndarray) -> np.ndarray:
    tr = np.empty(len(high))
    tr[0] = high[0] - low[0]
    for t in range(1, len(high)):
        tr[t] = max(
            high[t] - low[t],
            abs(high[t] - close[t - 1]),
            abs(low[t] - close[t - 1]),
        )
    return tr


def _wilders_atr(tr: np.ndarray, period: int) -> np.ndarray:
    atr = np.full(len(tr), np.nan, dtype=float)
    if len(tr) < period:
        return atr
    atr[period - 1] = float(np.mean(tr[:period]))
    for t in range(period, len(tr)):
        atr[t] = (atr[t - 1] * (period - 1) + tr[t]) / period
    return atr


def _hv_series(close: pd.Series, window: int, timeframe: str) -> pd.Series:
    log_ret = np.log(close / close.shift(1))
    stdev = log_ret.rolling(window=window, min_periods=window).std(ddof=1)
    return stdev * np.sqrt(annualization_factor(timeframe))


def _percentile_rank(current: float, history: np.ndarray) -> float | None:
    """Percentile (0..100) of ``current`` within ``history``."""
    if not np.isfinite(current) or len(history) < MIN_HV_HISTORY:
        return None
    below_or_equal = float(np.mean(history <= current))
    return round(below_or_equal * 100.0, 2)


def compute_volatility(
    candles: dict[str, pd.DataFrame],
    window: int = 20,
    timeframe: str = "1D",
) -> list[dict[str, Any]]:
    """Per-symbol volatility block.

    Row keys: ``symbol``, ``atr``, ``atr_pct``, ``hv_annualized``,
    ``hv_percentile``, ``rank`` (1 = lowest volatility), ``change`` (HV vs
    previous window), ``window``, ``sample_size``, ``as_of``. Symbols with
    fewer than 30 bars are omitted.
    """
    blocks: list[dict[str, Any]] = []
    raw_hv: dict[str, float] = {}

    for symbol, frame in candles.items():
        if frame is None or len(frame) < MIN_BARS:
            continue
        close = pd.to_numeric(frame["close"], errors="coerce")
        high = pd.to_numeric(frame["high"], errors="coerce")
        low = pd.to_numeric(frame["low"], errors="coerce")

        if close.dropna().empty or float(close.iloc[-1]) <= 0.0:
            continue

        high_arr = high.to_numpy(dtype=float)
        low_arr = low.to_numpy(dtype=float)
        close_arr = close.to_numpy(dtype=float)

        tr = _true_range(high_arr, low_arr, close_arr)
        atr_series = _wilders_atr(tr, ATR_PERIOD)
        atr_value = atr_series[-1]
        atr_pct = (atr_value / float(close_arr[-1]) * 100.0) if np.isfinite(atr_value) else None

        hv = _hv_series(close, int(window), timeframe)
        hv_valid = hv.dropna().to_numpy(dtype=float)
        hv_latest = float(hv.iloc[-1]) if pd.notna(hv.iloc[-1]) else None
        hv_prev = float(hv.iloc[-2]) if len(hv) >= 2 and pd.notna(hv.iloc[-2]) else None
        hv_change = (hv_latest - hv_prev) if hv_latest is not None and hv_prev is not None else None
        hv_percentile = _percentile_rank(hv_latest, hv_valid[:-1]) if hv_latest is not None else None

        if hv_latest is not None:
            raw_hv[str(symbol)] = hv_latest

        blocks.append(
            {
                "symbol": str(symbol),
                "atr": (round(float(atr_value), 8) if np.isfinite(atr_value) else None),
                "atr_pct": (round(atr_pct, 4) if atr_pct is not None else None),
                "hv_annualized": (round(hv_latest, 8) if hv_latest is not None else None),
                "hv_percentile": hv_percentile,
                "rank": None,  # filled cross-sectionally below
                "change": (round(hv_change, 8) if hv_change is not None else None),
                "window": int(window),
                "sample_size": int(len(frame)),
                "as_of": iso_z(frame.index[-1]),
            }
        )

    # Cross-sectional rank: 1 = lowest HV; ties share the lowest rank.
    if raw_hv:
        ordered = sorted(raw_hv.items(), key=lambda kv: kv[1])
        rank_map: dict[str, int] = {}
        current_rank = 1
        for pos, (symbol, hv_value) in enumerate(ordered, start=1):
            if pos > 1 and hv_value != ordered[pos - 2][1]:
                current_rank = pos
            rank_map[symbol] = current_rank
        for block in blocks:
            block["rank"] = rank_map.get(block["symbol"])

    return blocks
