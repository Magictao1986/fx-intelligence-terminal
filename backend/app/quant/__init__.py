"""Frozen public interface of the quant engine.

Owner: A0 (interface) / A3 (implementation). Do NOT rename or change these signatures.
The backend imports ONLY from `app.quant` (this module). All functions are pure:
no network, no DB, no filesystem, no global mutable state.

Conventions
-----------
* All pandas indexes are timezone-aware UTC DatetimeIndex, strictly increasing.
* `returns` frames hold **log returns** r = ln(P_t / P_{t-1}) in canonical pair
  direction (e.g. column "EURUSD" is EUR/USD), never prices.
* `candles` frames hold columns open, high, low, close (float) and optional volume.
* NaN means missing; functions must never forward-fill or interpolate raw prices.
"""

from __future__ import annotations

from typing import Sequence

import pandas as pd

from .common import CURRENCIES, PAIR_SYMBOLS
from .common import annualization_factor as _annualization_factor
from .strength import (
    build_strength_rows as _build_strength_rows,
    compute_currency_strength as _compute_currency_strength,
)
from .correlation import (
    compute_correlation as _compute_correlation,
    compute_rolling_correlation as _compute_rolling_correlation,
)
from .volatility import compute_volatility as _compute_volatility
from .indicators import compute_indicators as _compute_indicators

__all__ = [
    "CURRENCIES",
    "PAIR_SYMBOLS",
    "compute_currency_strength",
    "build_strength_rows",
    "compute_correlation",
    "compute_rolling_correlation",
    "compute_volatility",
    "compute_indicators",
    "annualization_factor",
]


def compute_currency_strength(
    returns: pd.DataFrame,
    weights: pd.Series | None = None,
) -> dict:
    """Weighted least squares solution of r(A/B) = S_A - S_B + eps with sum(S) = 0.

    Returns
    -------
    dict with keys:
      strengths      : pd.DataFrame  index=timestamp, columns=CURRENCIES (8)
      latest         : dict[str, float]
      constraint_sum : float         (abs < 1e-9 for every solved timestamp)
      pairs_used     : int           (number of pair columns actually used)
      sample_size    : int           (number of timestamps solved)
      quality        : str           ("OK" | "LOW" | "INSUFFICIENT")
    """
    return _compute_currency_strength(returns, weights)


def build_strength_rows(strengths: pd.DataFrame, latest_extras: dict | None = None) -> list[dict]:
    """Turn the `strengths` frame into API rows.

    Row keys: currency, strength, rank, change (vs previous solved timestamp, 0.0 if none),
    confidence (0..1), sample_size, quality.
    """
    return _build_strength_rows(strengths, latest_extras)


def compute_correlation(
    returns: pd.DataFrame,
    window: int = 100,
    method: str = "pearson",
) -> dict:
    """Correlation on log returns over the trailing `window` observations.

    method in {"pearson", "spearman"}. Uses pairwise-complete observations, requires >= 30
    overlapping observations per pair, otherwise the pair cell is None.

    Returns {"symbols", "matrix", "window", "method", "sample_size", "as_of", "note"}.
    """
    return _compute_correlation(returns, window=window, method=method)


def compute_rolling_correlation(a: pd.Series, b: pd.Series, window: int) -> pd.Series:
    """Rolling Pearson correlation of two return series, inner-joined on index."""
    return _compute_rolling_correlation(a, b, window)


def compute_volatility(
    candles: dict[str, pd.DataFrame],
    window: int = 20,
    timeframe: str = "1D",
) -> list[dict]:
    """Per-symbol volatility block.

    Row keys: symbol, atr, atr_pct, hv_annualized, hv_percentile, rank, change, window,
    sample_size, as_of. `hv_percentile` uses the symbol's own trailing history; `rank` is
    cross-sectional (1 = lowest volatility). Symbols with < 30 bars are omitted.
    """
    return _compute_volatility(candles, window=window, timeframe=timeframe)


def compute_indicators(candles: pd.DataFrame, indicators: Sequence[str]) -> dict:
    """Compute technical indicators from an OHLC frame.

    Accepted keys: ema20 ema50 ema100 ema200 sma20 sma50 sma200 rsi macd atr bb.
    Output example:
      {"ema20": [{"t": iso, "v": float}], "rsi14": [...],
       "macd": {"macd": [...], "signal": [...], "hist": [...]},
       "bb20": {"middle": [...], "upper": [...], "lower": [...]},
       "atr14": [...]}
    Warm-up values are dropped (never filled).
    """
    return _compute_indicators(candles, indicators)


def annualization_factor(timeframe: str) -> float:
    """1D -> 252, 1W -> 52, 1h -> 252*24, 4h -> 252*6, 30m -> 252*48, 15m -> 252*96,
    5m -> 252*288, 1m -> 252*1440. Unknown -> 252."""
    return _annualization_factor(timeframe)
