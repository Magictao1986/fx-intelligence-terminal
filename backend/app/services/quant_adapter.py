"""Bridge to the frozen quant engine (`app.quant`).

A3 owns `app.quant`; this module imports only the frozen public names. If the
engine stub returns no result (not yet implemented in this wave), a local,
contract-matching fallback keeps the backend honest and testable. When A3
lands its implementation, the primary delegation path is used unchanged.
"""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd

from app.core.enums import CURRENCIES, split_pair
from app.core.envelope import iso
from app import quant

ANNUALIZATION: dict[str, float] = {
    "1D": 252.0, "1W": 52.0, "1h": 252.0 * 24, "4h": 252.0 * 6,
    "30m": 252.0 * 48, "15m": 252.0 * 96, "5m": 252.0 * 288, "1m": 252.0 * 1440,
}


def annualization_factor(timeframe: str) -> float:
    try:
        return quant.annualization_factor(timeframe)
    except Exception:
        return ANNUALIZATION.get(timeframe, 252.0)


def _empty(result: Any) -> bool:
    return result is None or (isinstance(result, dict) and not result)


# --------------------------------------------------------------------------- #
# Currency strength
# --------------------------------------------------------------------------- #
def compute_currency_strength(returns: pd.DataFrame, weights: pd.Series | None = None) -> dict:
    try:
        result = quant.compute_currency_strength(returns, weights)
        if not _empty(result):
            return result
    except Exception:
        pass
    return _fallback_strength(returns)


def _fallback_strength(returns: pd.DataFrame) -> dict:
    currencies = CURRENCIES
    pairs: list[tuple[str, np.ndarray]] = []
    for sym in returns.columns:
        parts = split_pair(str(sym))
        if parts is None:
            continue
        a, b = parts
        row = np.zeros(len(currencies))
        row[currencies.index(a)] = 1.0
        row[currencies.index(b)] = -1.0
        pairs.append((str(sym), row))

    S = np.full((len(returns), len(currencies)), np.nan)
    used_counts: list[int] = []
    for i, (_ts, row_r) in enumerate(returns.iterrows()):
        r_vals: list[float] = []
        x_rows: list[np.ndarray] = []
        for sym, xrow in pairs:
            val = row_r.get(sym)
            if pd.notna(val):
                r_vals.append(float(val))
                x_rows.append(xrow)
        used_counts.append(len(r_vals))
        if len(r_vals) >= 4:
            x_mat = np.array(x_rows)
            sol, *_ = np.linalg.lstsq(x_mat, np.array(r_vals), rcond=None)
            sol = sol - sol.mean()  # enforce sum(S)=0
            S[i] = sol

    strengths = pd.DataFrame(S, index=returns.index, columns=currencies)
    valid = strengths.dropna(how="all")
    if len(valid) == 0:
        latest = {c: 0.0 for c in currencies}
        constraint_sum = 0.0
        sample_size = 0
        quality = "INSUFFICIENT"
        pairs_used = 0
    else:
        last = valid.iloc[-1]
        latest = {c: float(last[c]) for c in currencies}
        constraint_sum = float(np.nansum(last.values))
        pairs_used = used_counts[-1]
        sample_size = len(valid)
        quality = "OK" if pairs_used >= 12 else ("LOW" if pairs_used >= 4 else "INSUFFICIENT")

    return {
        "strengths": strengths, "latest": latest, "constraint_sum": constraint_sum,
        "pairs_used": pairs_used, "sample_size": sample_size, "quality": quality,
    }


def build_strength_rows(strengths: pd.DataFrame, latest_extras: dict | None = None) -> list[dict]:
    try:
        rows = quant.build_strength_rows(strengths, latest_extras)
        if rows:
            return rows
    except Exception:
        pass
    return _fallback_strength_rows(strengths, latest_extras or {})


def _fallback_strength_rows(strengths: pd.DataFrame, extras: dict) -> list[dict]:
    valid = strengths.dropna(how="all")
    if len(valid) == 0:
        return []
    last = valid.iloc[-1]
    prev = valid.iloc[-2] if len(valid) > 1 else None
    pairs_used = extras.get("pairs_used", 28)
    sample_size = extras.get("sample_size", len(valid))
    quality = extras.get("quality", "OK")
    confidence = min(1.0, pairs_used / 28.0)

    rows: list[dict] = []
    for rank, (ccy, val) in enumerate(last.sort_values(ascending=False).items(), start=1):
        change = float(last[ccy] - prev[ccy]) if prev is not None else 0.0
        rows.append({
            "currency": ccy, "strength": float(val), "rank": rank, "change": change,
            "confidence": round(confidence, 4), "sample_size": sample_size, "quality": quality,
        })
    return rows


# --------------------------------------------------------------------------- #
# Correlation
# --------------------------------------------------------------------------- #
def compute_correlation(returns: pd.DataFrame, window: int = 100, method: str = "pearson") -> dict:
    try:
        result = quant.compute_correlation(returns, window, method)
        if not _empty(result):
            return result
    except Exception:
        pass
    return _fallback_correlation(returns, window, method)


def _fallback_correlation(returns: pd.DataFrame, window: int, method: str) -> dict:
    sub = returns.tail(window)
    cols = list(sub.columns)
    n = len(cols)
    matrix: list[list[float | None]] = [[None] * n for _ in range(n)]
    sample_size = 0
    for i, a in enumerate(cols):
        matrix[i][i] = 1.0
        sample_size = max(sample_size, int(sub[a].dropna().shape[0]))
        for j in range(i + 1, n):
            b = cols[j]
            pair = sub[[a, b]].dropna()
            if len(pair) >= 30:
                corr = pair[a].corr(pair[b], method=method)
                matrix[i][j] = matrix[j][i] = (None if pd.isna(corr) else float(corr))
            else:
                matrix[i][j] = matrix[j][i] = None
    as_of = iso(sub.index[-1]) if len(sub) else None
    return {
        "symbols": cols, "matrix": matrix, "window": window, "method": method,
        "sample_size": sample_size, "as_of": as_of,
        "note": "computed on log returns, not prices",
    }


# --------------------------------------------------------------------------- #
# Volatility
# --------------------------------------------------------------------------- #
def compute_volatility(candles: dict[str, pd.DataFrame], window: int = 20,
                       timeframe: str = "1D") -> list[dict]:
    try:
        result = quant.compute_volatility(candles, window, timeframe)
        if result:
            return result
    except Exception:
        pass
    return _fallback_volatility(candles, window, timeframe)


def _fallback_volatility(candles: dict[str, pd.DataFrame], window: int, timeframe: str) -> list[dict]:
    ann = annualization_factor(timeframe)
    rows: list[dict] = []
    for symbol, df in candles.items():
        if len(df) < 30:
            continue
        close = df["close"].astype(float)
        high = df["high"].astype(float)
        low = df["low"].astype(float)
        prev_close = close.shift()
        tr = pd.concat([(high - low), (high - prev_close).abs(), (low - prev_close).abs()],
                       axis=1).max(axis=1)
        atr14 = tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
        atr = float(atr14.iloc[-1])
        last_close = float(close.iloc[-1])
        atr_pct = (atr / last_close * 100.0) if last_close else None

        logret = np.log(close / close.shift()).dropna()
        hv = float(logret.tail(window).std() * np.sqrt(ann)) if len(logret) >= 2 else None
        history = logret.tail(max(window, len(logret)))
        hv_percentile = float((history <= hv).mean() * 100.0) if hv is not None and len(history) else None
        prev_atr = float(atr14.iloc[-2]) if len(atr14) >= 2 else atr
        rows.append({
            "symbol": symbol, "atr": atr, "atr_pct": atr_pct, "hv_annualized": hv,
            "hv_percentile": hv_percentile, "rank": None, "change": atr - prev_atr,
            "window": window, "sample_size": len(df), "as_of": iso(df.index[-1]),
        })
    order = sorted(rows, key=lambda r: r["hv_annualized"] if r["hv_annualized"] is not None else 1e9)
    for i, row in enumerate(order, start=1):
        row["rank"] = i
    return rows


# --------------------------------------------------------------------------- #
# Indicators
# --------------------------------------------------------------------------- #
def compute_indicators(candles: pd.DataFrame, indicators: Sequence[str]) -> dict:
    try:
        result = quant.compute_indicators(candles, indicators)
        if result:
            return result
    except Exception:
        pass
    return _fallback_indicators(candles, indicators)


def _series_out(s: pd.Series) -> list[dict]:
    out: list[dict] = []
    for ts, val in s.items():
        if pd.notna(val):
            out.append({"t": iso(ts), "v": round(float(val), 6)})
    return out


def _fallback_indicators(df: pd.DataFrame, indicators: Sequence[str]) -> dict:
    close = df["close"].astype(float)
    high = df["high"].astype(float)
    low = df["low"].astype(float)
    out: dict[str, Any] = {}

    def ema(n: int) -> pd.Series:
        return close.ewm(span=n, adjust=False, min_periods=n).mean()

    def sma(n: int) -> pd.Series:
        return close.rolling(window=n, min_periods=n).mean()

    for ind in indicators:
        if ind.startswith("ema"):
            n = int(ind[3:])
            out[ind] = _series_out(ema(n))
        elif ind.startswith("sma"):
            n = int(ind[3:])
            out[ind] = _series_out(sma(n))
        elif ind == "rsi":
            delta = close.diff()
            gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
            loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
            rs = gain / loss.replace(0, np.nan)
            rsi = 100 - 100 / (1 + rs)
            out["rsi14"] = _series_out(rsi)
        elif ind == "atr":
            prev_close = close.shift()
            tr = pd.concat([(high - low), (high - prev_close).abs(), (low - prev_close).abs()],
                           axis=1).max(axis=1)
            atr = tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
            out["atr14"] = _series_out(atr)
        elif ind == "macd":
            macd_line = ema(12) - ema(26)
            signal = macd_line.ewm(span=9, adjust=False).mean()
            hist = macd_line - signal
            out["macd"] = {"macd": _series_out(macd_line), "signal": _series_out(signal),
                            "hist": _series_out(hist)}
        elif ind == "bb":
            mid = sma(20)
            std = close.rolling(window=20, min_periods=20).std()
            out["bb20"] = {
                "middle": _series_out(mid),
                "upper": _series_out(mid + 2 * std),
                "lower": _series_out(mid - 2 * std),
            }
    return out
