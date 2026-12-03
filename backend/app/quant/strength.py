"""Currency strength model: weighted least squares on log returns.

Model (ADR-0005):

    r(A/B)_t = S_A,t - S_B,t + eps_t,   sum_currency S = 0

The model is solved independently per timestamp. Pairs with a missing return
at that timestamp are skipped; weights reflect data quality (reference/EOD <
delayed < live). The identifying constraint ``sum(S) = 0`` is enforced by
eliminating the first currency and then projecting the solution onto the
zero-sum hyperplane, which keeps the residual orthogonal to the constraint.
"""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Any

import numpy as np
import pandas as pd

from .common import CURRENCIES, PAIR_SYMBOLS

#: Minimum number of usable pairs at a timestamp to attempt a solve.
MIN_PAIRS_SOLVE = 6
#: Timestamps with fewer than this many pairs are flagged ``LOW`` quality.
MIN_PAIRS_OK = 12


def _pair_components(symbol: str) -> tuple[str, str]:
    """Split a canonical pair symbol into (base, quote)."""
    return symbol[:3], symbol[3:]


def _solve_timestamp(
    rows: list[tuple[str, str, str, float]],
    weights: dict[str, float],
    currencies: list[str],
) -> tuple[np.ndarray | None, int, str, list[str], int]:
    """Solve one timestamp.

    Returns (strengths vector or None, pairs_used, quality).
    """
    index = {c: i for i, c in enumerate(currencies)}
    usable: list[tuple[str, str, str, float, float]] = []
    for symbol, base, quote, ret in rows:
        if base not in index or quote not in index:
            continue
        if not np.isfinite(ret):
            continue
        weight = float(weights.get(symbol, 1.0))
        if not np.isfinite(weight) or weight <= 0.0:
            weight = 1.0
        usable.append((symbol, base, quote, ret, weight))

    n_used = len(usable)
    if n_used < MIN_PAIRS_SOLVE:
        return None, n_used, "INSUFFICIENT", [], 0

    # Connected-component decomposition: only the component attached to the
    # anchor currency is identifiable; currencies in other components are
    # left missing (NaN), never filled with synthetic neutral zeros.
    adj: dict[str, list[str]] = defaultdict(list)
    for _symbol, base, quote, _ret, _weight in usable:
        adj[base].append(quote)
        adj[quote].append(base)

    anchor = currencies[0] if currencies[0] in adj else next(iter(adj))
    seen = {anchor}
    queue = deque([anchor])
    while queue:
        node = queue.popleft()
        for neighbour in adj[node]:
            if neighbour not in seen:
                seen.add(neighbour)
                queue.append(neighbour)

    active = [c for c in currencies if c in seen]
    active_index = {c: i for i, c in enumerate(active)}
    m = len(active)

    A = np.zeros((n_used, m))
    b = np.zeros(n_used)
    w = np.zeros(n_used)
    row_k = 0
    for _symbol, base, quote, ret, weight in usable:
        if base not in active_index or quote not in active_index:
            continue
        A[row_k, active_index[base]] = 1.0
        A[row_k, active_index[quote]] = -1.0
        b[row_k] = ret
        w[row_k] = weight
        row_k += 1
    A, b, w = A[:row_k], b[:row_k], w[:row_k]
    if row_k < MIN_PAIRS_SOLVE:
        return None, row_k, "INSUFFICIENT", active, row_k

    # Eliminate the local anchor: S_0 = -sum_{j>=1} S_j; reduced design row
    # A'[k, j] = A[k, j+1] - A[k, 0].
    Areduced = A[:, 1:] - A[:, [0]]
    sqrt_w = np.sqrt(w)
    s, *_ = np.linalg.lstsq(Areduced * sqrt_w[:, None], b * sqrt_w, rcond=None)

    local = np.empty(m)
    local[1:] = s
    local[0] = -float(np.sum(s))
    # Project onto the zero-sum hyperplane so the component sums to ~0 exactly.
    local = local - local.mean()

    # Unidentifiable currencies are missing, never synthetic neutral zeros.
    strengths = np.full(len(currencies), np.nan)
    for c, value in zip(active, local):
        strengths[index[c]] = value

    quality = "OK" if row_k >= MIN_PAIRS_OK and len(active) == len(currencies) else "LOW"
    active_pairs = sum(1 for symbol, base, quote, ret, weight in usable
                       if base in active_index and quote in active_index)
    return strengths, row_k, quality, active, active_pairs


def compute_currency_strength(
    returns: pd.DataFrame,
    weights: pd.Series | None = None,
) -> dict:
    """Weighted least squares solution of ``r(A/B) = S_A - S_B + eps`` with
    ``sum(S) = 0``.

    Parameters
    ----------
    returns:
        DataFrame of **log returns** indexed by timestamp; columns are pair
        symbols in canonical direction (e.g. ``EURUSD`` = EUR/USD).
    weights:
        Optional Series indexed by pair symbol; data-quality weights. Missing
        weights default to 1.0. Non-positive/non-finite weights are reset to 1.0.

    Returns
    -------
    dict with keys ``strengths`` (DataFrame, index=timestamp, columns=8
    currencies), ``latest`` (dict currency -> strength), ``constraint_sum``
    (float, abs < 1e-9 for every solved timestamp), ``pairs_used``,
    ``sample_size`` (number of solved timestamps), ``quality``
    (``OK`` | ``LOW`` | ``INSUFFICIENT``).
    """
    if returns is None or returns.empty:
        return {
            "strengths": pd.DataFrame(columns=CURRENCIES),
            "latest": {},
            "constraint_sum": 0.0,
            "pairs_used": 0,
            "sample_size": 0,
            "quality": "INSUFFICIENT",
            "active_currencies": [],
            "active_pairs": 0,
            "unavailable_currencies": list(CURRENCIES),
        }

    weight_map: dict[str, float] = {}
    if weights is not None and not weights.empty:
        weight_map = {str(k): float(v) for k, v in weights.items()}

    currencies = CURRENCIES
    solved_rows: list[pd.Series] = []
    solved_index: list[pd.Timestamp] = []
    pairs_used_latest = 0
    quality_latest = "INSUFFICIENT"
    active_latest: list[str] = []
    active_pairs_latest = 0
    constraint_sum = 0.0

    for stamp, row in returns.iterrows():
        rows: list[tuple[str, str, str, float]] = []
        for symbol, value in row.items():
            base, quote = _pair_components(str(symbol))
            rows.append((str(symbol), base, quote, float(value) if pd.notna(value) else np.nan))

        strengths, n_used, quality, active, active_pairs = _solve_timestamp(rows, weight_map, currencies)
        if strengths is None:
            continue

        solved_rows.append(pd.Series(strengths, index=currencies))
        solved_index.append(stamp)
        pairs_used_latest = n_used
        quality_latest = quality
        active_latest = active
        active_pairs_latest = active_pairs
        constraint_sum = float(np.nansum(strengths))

    if solved_rows:
        strengths_frame = pd.DataFrame(solved_rows, index=pd.DatetimeIndex(solved_index))
        latest = {k: float(v) for k, v in strengths_frame.iloc[-1].items() if pd.notna(v)}
        sample_size = len(solved_rows)
    else:
        strengths_frame = pd.DataFrame(columns=currencies)
        latest = {}
        sample_size = 0
        pairs_used_latest = 0
        quality_latest = "INSUFFICIENT"
        constraint_sum = 0.0

    return {
        "strengths": strengths_frame,
        "latest": latest,
        "constraint_sum": constraint_sum,
        "pairs_used": pairs_used_latest,
        "sample_size": sample_size,
        "quality": quality_latest,
        "active_currencies": active_latest,
        "active_pairs": active_pairs_latest,
        "unavailable_currencies": [c for c in CURRENCIES if c not in active_latest],
    }


def build_strength_rows(
    strengths: pd.DataFrame,
    latest_extras: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Turn the ``strengths`` frame into API rows.

    Row keys: ``currency``, ``strength``, ``rank`` (1 = strongest), ``change``
    (vs previous solved timestamp, 0.0 if none), ``confidence`` (0..1),
    ``sample_size``, ``quality``.

    ``latest_extras`` may carry ``sample_size``, ``quality``, ``pairs_used`` and
    an explicit ``confidence``; otherwise confidence is derived from the number
    of pairs and the quality flag.
    """
    extras = latest_extras or {}
    if strengths is None or strengths.empty:
        return []

    valid = strengths.dropna(how="all")
    if valid.empty:
        return []

    latest_row = valid.iloc[-1]
    prev_row = valid.iloc[-2] if len(valid) >= 2 else None

    sample_size = int(extras.get("sample_size", 0))
    quality = str(extras.get("quality", "INSUFFICIENT"))
    pairs_used = int(extras.get("pairs_used", sample_size))

    # Confidence is local to the identifiable component: pair density within
    # that component multiplied by currency coverage. Disconnected currencies
    # have no numeric confidence and no rank.
    active = [c for c in latest_row.index if pd.notna(latest_row[c])]
    max_component_pairs = len(active) * (len(active) - 1) / 2
    component_density = min(1.0, pairs_used / max_component_pairs) if max_component_pairs else 0.0
    currency_coverage = len(active) / len(latest_row.index)
    discount = {"OK": 1.0, "LOW": 0.7}.get(quality, 0.0)
    confidence = min(1.0, max(0.0, component_density * currency_coverage * discount))
    is_complete = len(active) == len(latest_row.index)

    order = latest_row.dropna().sort_values(ascending=False)
    rank_map = {currency: rank for rank, currency in enumerate(order.index, start=1)}

    # The zero-sum constraint is applied over whichever currencies are
    # identifiable at that timestamp. If that set changes between two
    # snapshots the centering shifts, so every surviving currency moves by the
    # same offset even when none of their pair returns changed. Such a delta is
    # an artefact of the coverage set, not a market move.
    latest_active = {c for c in latest_row.index if pd.notna(latest_row[c])}
    prev_active = (
        {c for c in prev_row.index if pd.notna(prev_row[c])} if prev_row is not None else set()
    )
    if prev_row is None or prev_active != latest_active:
        comparable = False
        change_reason = (
            "NO_PREVIOUS_SAMPLE" if prev_row is None else "COVERAGE_SET_CHANGED"
        )
    else:
        comparable = True
        change_reason = None

    rows: list[dict[str, Any]] = []
    for currency, strength in latest_row.items():
        available = pd.notna(strength)
        prev_value = prev_row[currency] if prev_row is not None else np.nan
        change = (
            float(strength - prev_value)
            if available and comparable and pd.notna(prev_value)
            else None
        )
        rows.append(
            {
                "currency": str(currency),
                "strength": float(strength) if available else None,
                "rank": int(rank_map[currency]) if available else None,
                "change": change,
                "change_comparable": bool(available and comparable),
                "change_reason": (change_reason if available else None),
                "confidence": confidence if available else None,
                "sample_size": sample_size,
                "quality": quality if available else "UNAVAILABLE",
                "available": bool(available),
                "reason": None if available else "CURRENCY_NOT_IN_IDENTIFIABLE_COMPONENT",
            }
        )
    return rows
