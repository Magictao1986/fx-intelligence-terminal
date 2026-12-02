"""Correlation on log returns (ADR-0005: prices are never correlated directly).

Pearson and Spearman are computed on pairwise-complete observations over the
trailing window. Pairs with fewer than ``MIN_OVERLAP`` overlapping observations
return a ``None`` cell instead of a spurious estimate.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import rankdata

#: Minimum overlapping observations for a non-None correlation cell.
MIN_OVERLAP = 30
#: Allowed correlation methods.
_METHODS = ("pearson", "spearman")
#: Valid window range (API_SPEC).
WINDOW_MIN, WINDOW_MAX = 10, 500


def _validate(window: int, method: str) -> None:
    if method not in _METHODS:
        raise ValueError(f"method must be one of {_METHODS}, got {method!r}")
    if not isinstance(window, (int, np.integer)) or not (WINDOW_MIN <= int(window) <= WINDOW_MAX):
        raise ValueError(f"window must be an integer in [{WINDOW_MIN}, {WINDOW_MAX}], got {window!r}")


def _pearson(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 2:
        return None
    if np.std(x) == 0.0 or np.std(y) == 0.0:
        return None
    corr = np.corrcoef(x, y)[0, 1]
    if not np.isfinite(corr):
        return None
    return float(corr)


def _spearman(x: np.ndarray, y: np.ndarray) -> float | None:
    if len(x) < 2:
        return None
    rx = rankdata(x, method="average")
    ry = rankdata(y, method="average")
    if np.std(rx) == 0.0 or np.std(ry) == 0.0:
        return None
    corr = np.corrcoef(rx, ry)[0, 1]
    if not np.isfinite(corr):
        return None
    return float(corr)


def _pairwise_complete(frame: pd.DataFrame, i: int, j: int) -> tuple[np.ndarray, np.ndarray]:
    pair = frame.iloc[:, [i, j]]
    pair = pair.dropna()
    return pair.iloc[:, 0].to_numpy(dtype=float), pair.iloc[:, 1].to_numpy(dtype=float)


def compute_correlation(
    returns: pd.DataFrame,
    window: int = 100,
    method: str = "pearson",
) -> dict:
    """Correlation matrix on log returns over the trailing ``window``.

    Returns ``{"symbols", "matrix", "window", "method", "sample_size",
    "as_of", "note"}``. Cells with fewer than 30 overlapping observations are
    ``None``.
    """
    _validate(window, method)

    if returns is None or returns.empty:
        return {
            "symbols": [],
            "matrix": [],
            "window": window,
            "method": method,
            "sample_size": 0,
            "as_of": None,
            "note": "computed on log returns, not prices",
        }

    symbols = [str(c) for c in returns.columns]
    tail = returns.iloc[-int(window):] if len(returns) > int(window) else returns

    complete_rows = tail.dropna()
    sample_size = int(len(complete_rows))

    matrix: list[list[float | None]] = []
    for i, _ in enumerate(symbols):
        row: list[float | None] = []
        for j, _ in enumerate(symbols):
            if i == j:
                row.append(1.0)
                continue
            x, y = _pairwise_complete(tail, i, j)
            if len(x) < MIN_OVERLAP:
                row.append(None)
                continue
            value = _spearman(x, y) if method == "spearman" else _pearson(x, y)
            row.append(value)
        matrix.append(row)

    as_of = tail.index[-1] if len(tail) else None
    return {
        "symbols": symbols,
        "matrix": matrix,
        "window": int(window),
        "method": method,
        "sample_size": sample_size,
        "as_of": as_of,
        "note": "computed on log returns, not prices",
    }


def compute_rolling_correlation(a: pd.Series, b: pd.Series, window: int) -> pd.Series:
    """Rolling Pearson correlation of two return series, inner-joined on index.

    Warm-up values are NaN; the returned Series keeps the inner-joined index.
    """
    if not isinstance(window, (int, np.integer)) or window < 2:
        raise ValueError("window must be an integer >= 2")
    if a is None or b is None or a.empty or b.empty:
        return pd.Series(dtype=float)

    joined = pd.concat([a.rename("a"), b.rename("b")], axis=1, join="inner").dropna()
    if len(joined) < window:
        return pd.Series(np.nan, index=joined.index, dtype=float)

    rolling = joined["a"].rolling(int(window)).corr(joined["b"])
    return rolling.rename(None)
