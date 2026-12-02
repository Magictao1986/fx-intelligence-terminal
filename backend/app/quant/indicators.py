"""Technical indicators on an OHLC frame.

Implemented indicators: EMA(20/50/100/200), SMA(20/50/200), RSI(14, Wilder),
MACD(12,26,9), ATR(14, Wilder), Bollinger(20, 2 sigma). Warm-up values are
dropped (never filled with 0 or the previous value). Every series is returned as
``[{"t": iso8601Z, "v": float}]``; MACD and Bollinger return grouped records.
"""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd

from .common import series_to_records

#: Accepted indicator keys and their output labels.
_INDICATOR_LABELS: dict[str, str] = {
    "ema20": "ema20",
    "ema50": "ema50",
    "ema100": "ema100",
    "ema200": "ema200",
    "sma20": "sma20",
    "sma50": "sma50",
    "sma200": "sma200",
    "rsi": "rsi14",
    "macd": "macd",
    "atr": "atr14",
    "bb": "bb20",
}

RSI_PERIOD = 14
MACD_FAST, MACD_SLOW, MACD_SIGNAL = 12, 26, 9
BB_PERIOD, BB_STD = 20, 2.0
ATR_PERIOD = 14


# ---------------------------------------------------------------------------
# Core series builders (return aligned Series; NaN in warm-up)
# ---------------------------------------------------------------------------


def _ema(close: pd.Series, period: int) -> pd.Series:
    if len(close) < period:
        return pd.Series(np.nan, index=close.index, dtype=float)
    alpha = 2.0 / (period + 1.0)
    out = np.full(len(close), np.nan, dtype=float)
    out[period - 1] = float(close.iloc[:period].mean())
    for t in range(period, len(close)):
        out[t] = alpha * out[t - 1] + (1.0 - alpha) * float(close.iloc[t])
    return pd.Series(out, index=close.index)


def _sma(close: pd.Series, period: int) -> pd.Series:
    return close.rolling(window=period, min_periods=period).mean()


def _rsi(close: pd.Series, period: int = RSI_PERIOD) -> pd.Series:
    if len(close) < period + 1:
        return pd.Series(np.nan, index=close.index, dtype=float)
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)

    avg_gain = float(gain.iloc[1:period + 1].mean())
    avg_loss = float(loss.iloc[1:period + 1].mean())

    out = np.full(len(close), np.nan, dtype=float)
    out[period] = _rsi_value(avg_gain, avg_loss)
    for t in range(period + 1, len(close)):
        avg_gain = (avg_gain * (period - 1) + float(gain.iloc[t])) / period
        avg_loss = (avg_loss * (period - 1) + float(loss.iloc[t])) / period
        out[t] = _rsi_value(avg_gain, avg_loss)
    return pd.Series(out, index=close.index)


def _rsi_value(avg_gain: float, avg_loss: float) -> float:
    if avg_loss == 0.0:
        return 100.0 if avg_gain > 0.0 else 50.0
    if avg_gain == 0.0:
        return 0.0
    rs = avg_gain / avg_loss
    return 100.0 - 100.0 / (1.0 + rs)


def _macd(close: pd.Series) -> dict[str, pd.Series]:
    ema_fast = _ema(close, MACD_FAST)
    ema_slow = _ema(close, MACD_SLOW)
    macd = ema_fast - ema_slow

    valid = macd.dropna()
    signal = pd.Series(np.nan, index=close.index, dtype=float)
    if len(valid) >= MACD_SIGNAL:
        seed = float(valid.iloc[:MACD_SIGNAL].mean())
        sig_values = np.full(len(close), np.nan, dtype=float)
        first_valid = valid.index[MACD_SIGNAL - 1]
        sig_values[close.index.get_loc(first_valid)] = seed
        alpha = 2.0 / (MACD_SIGNAL + 1.0)
        valid_positions = close.index.get_indexer(valid.index)
        for k in range(MACD_SIGNAL, len(valid)):
            prev = sig_values[valid_positions[k - 1]]
            sig_values[valid_positions[k]] = alpha * prev + (1.0 - alpha) * float(valid.iloc[k])
        signal = pd.Series(sig_values, index=close.index)

    hist = macd - signal
    return {"macd": macd, "signal": signal, "hist": hist}


def _atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = ATR_PERIOD) -> pd.Series:
    if len(close) < period:
        return pd.Series(np.nan, index=close.index, dtype=float)
    tr = np.full(len(close), np.nan, dtype=float)
    tr[0] = float(high.iloc[0] - low.iloc[0])
    for t in range(1, len(close)):
        tr[t] = max(
            float(high.iloc[t] - low.iloc[t]),
            abs(float(high.iloc[t] - close.iloc[t - 1])),
            abs(float(low.iloc[t] - close.iloc[t - 1])),
        )
    atr = np.full(len(close), np.nan, dtype=float)
    atr[period - 1] = float(np.mean(tr[:period]))
    for t in range(period, len(close)):
        atr[t] = (atr[t - 1] * (period - 1) + tr[t]) / period
    return pd.Series(atr, index=close.index)


def _bollinger(close: pd.Series, period: int = BB_PERIOD, num_std: float = BB_STD) -> dict[str, pd.Series]:
    middle = _sma(close, period)
    std = close.rolling(window=period, min_periods=period).std(ddof=1)
    upper = middle + num_std * std
    lower = middle - num_std * std
    return {"middle": middle, "upper": upper, "lower": lower}


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def compute_indicators(candles: pd.DataFrame, indicators: Sequence[str]) -> dict:
    """Compute technical indicators from an OHLC frame.

    Accepted keys: ``ema20 ema50 ema100 ema200 sma20 sma50 sma200 rsi macd
    atr bb``. Unknown keys raise ``ValueError``. Warm-up values are dropped;
    empty/non-finite inputs return empty series with a warning entry.
    """
    requested = list(indicators or [])
    unknown = [key for key in requested if key not in _INDICATOR_LABELS]
    if unknown:
        raise ValueError(f"unknown indicator(s): {unknown}")

    warnings: list[str] = []
    result: dict[str, Any] = {"warnings": warnings}

    if candles is None or candles.empty:
        warnings.append("empty candle frame; all indicator series omitted")
        for key in requested:
            label = _INDICATOR_LABELS[key]
            if key in ("macd", "bb"):
                result[label] = {"macd": [], "signal": [], "hist": []} if key == "macd" else {
                    "middle": [], "upper": [], "lower": []
                }
            else:
                result[label] = []
        return result

    close = pd.to_numeric(candles["close"], errors="coerce")
    high = pd.to_numeric(candles["high"], errors="coerce") if "high" in candles else close
    low = pd.to_numeric(candles["low"], errors="coerce") if "low" in candles else close

    finite_close = close.dropna()
    if len(finite_close) < 2 or (finite_close <= 0).any():
        warnings.append("insufficient non-positive/finite close prices; series omitted")
        for key in requested:
            label = _INDICATOR_LABELS[key]
            result[label] = {"macd": [], "signal": [], "hist": []} if key == "macd" else (
                {"middle": [], "upper": [], "lower": []} if key == "bb" else []
            )
        return result

    series_close = close
    series_high = high
    series_low = low

    for key in requested:
        label = _INDICATOR_LABELS[key]
        if key.startswith("ema"):
            period = int(key[3:])
            result[label] = series_to_records(series_close.index, _ema(series_close, period))
        elif key.startswith("sma"):
            period = int(key[3:])
            result[label] = series_to_records(series_close.index, _sma(series_close, period))
        elif key == "rsi":
            result[label] = series_to_records(series_close.index, _rsi(series_close))
        elif key == "atr":
            result[label] = series_to_records(series_close.index, _atr(series_high, series_low, series_close))
        elif key == "macd":
            groups = _macd(series_close)
            result[label] = {
                part: series_to_records(series_close.index, series)
                for part, series in groups.items()
            }
        elif key == "bb":
            groups = _bollinger(series_close)
            result[label] = {
                part: series_to_records(series_close.index, series)
                for part, series in groups.items()
            }

    return result
