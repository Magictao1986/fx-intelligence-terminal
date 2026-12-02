"""Shared helpers for the quant engine.

Pure functions only: no network, no DB, no filesystem, no mutable global state.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

#: The eight tracked currencies, in the frozen A0 order.
CURRENCIES: list[str] = ["USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"]

#: Full major pair grid in canonical quote direction.
PAIR_SYMBOLS: list[str] = [
    "EURUSD", "EURGBP", "EURJPY", "EURCHF", "EURCAD", "EURAUD", "EURNZD",
    "GBPUSD", "GBPJPY", "GBPCHF", "GBPCAD", "GBPAUD", "GBPNZD",
    "AUDUSD", "AUDJPY", "AUDCHF", "AUDCAD", "AUDNZD",
    "NZDUSD", "NZDJPY", "NZDCHF", "NZDCAD",
    "USDJPY", "USDCHF", "USDCAD",
    "CADJPY", "CADCHF", "CHFJPY",
]

# ---------------------------------------------------------------------------
# Annualisation factors (ADR-0005, frozen by A0)
# ---------------------------------------------------------------------------

_ANNUALIZATION: dict[str, float] = {
    "1D": 252.0,
    "1W": 52.0,
    "1h": 252.0 * 24.0,
    "4h": 252.0 * 6.0,
    "30m": 252.0 * 48.0,
    "15m": 252.0 * 96.0,
    "5m": 252.0 * 288.0,
    "1m": 252.0 * 1440.0,
}

#: Default annualisation factor when the timeframe is unknown (1D-like).
DEFAULT_ANNUALIZATION: float = 252.0


def annualization_factor(timeframe: str) -> float:
    """Annualisation factor for a timeframe string.

    1D -> 252, 1W -> 52, 1h -> 252*24, 4h -> 252*6, 30m -> 252*48,
    15m -> 252*96, 5m -> 252*288, 1m -> 252*1440. Unknown -> 252.
    """
    if timeframe is None:
        return DEFAULT_ANNUALIZATION
    return _ANNUALIZATION.get(str(timeframe).strip(), DEFAULT_ANNUALIZATION)


# ---------------------------------------------------------------------------
# Timestamp formatting
# ---------------------------------------------------------------------------


def iso_z(ts: Any) -> str | None:
    """Format a pandas/numpy timestamp as ISO-8601 with trailing ``Z``.

    Naive timestamps are treated as UTC; NaN/None -> ``None``.
    """
    if ts is None or (isinstance(ts, float) and math.isnan(ts)):
        return None
    try:
        stamp = pd.Timestamp(ts)
    except (ValueError, TypeError):
        return None
    if pd.isna(stamp):
        return None
    text = stamp.isoformat()
    if text.endswith("Z"):
        return text
    if text.endswith("+00:00"):
        return text[:-6] + "Z"
    # Naive timestamp: document the UTC assumption rather than shifting it.
    if "+" not in text and "-" not in text[10:]:
        text = text + "Z"
    return text


def series_to_records(index: pd.Index, values: pd.Series) -> list[dict[str, Any]]:
    """Turn an aligned index/value pair into ``[{"t": iso, "v": float}]`` records.

    Warm-up (NaN) values are dropped, never filled with 0 or a previous value.
    """
    records: list[dict[str, Any]] = []
    for stamp, value in zip(index, values):
        if value is None or pd.isna(value):
            continue
        records.append({"t": iso_z(stamp), "v": float(value)})
    return records


def safe_float(value: Any) -> float | None:
    """Coerce to float; NaN/inf/non-numeric -> ``None``."""
    try:
        out = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(out):
        return None
    return out


def finite_array(series: pd.Series) -> np.ndarray:
    """Return the finite float values of a series, dropping NaN/inf."""
    arr = pd.to_numeric(series, errors="coerce").to_numpy(dtype=float)
    return arr[np.isfinite(arr)]
