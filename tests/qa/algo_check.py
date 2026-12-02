#!/usr/bin/env python3
"""Independent QA re-implementation of RSI(14, Wilder) and ATR(14, Wilder).

This script deliberately does NOT import anything from ``app.quant``. It fetches
candles + indicator series from a running terminal over HTTP, recomputes the two
indicators from scratch in pure Python, and compares the overlapping tail.

Usage:
    python tests/qa/algo_check.py --base http://127.0.0.1:8030
    python tests/qa/algo_check.py --base http://127.0.0.1:8030 --lookback 30 --tol 1e-6

Exit code 0 = all within tolerance; 1 = at least one indicator exceeds tolerance.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request

PERIOD = 14


def http_get(base: str, path: str) -> dict:
    url = base.rstrip("/") + path
    with urllib.request.urlopen(url, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def wilder_rsi(closes: list[float], period: int = PERIOD) -> dict[str, float]:
    """Standard Wilder RSI. Returns {timestamp_index: rsi} for valid positions."""
    n = len(closes)
    out: dict[int, float] = {}
    if n < period + 1:
        return out

    gains: list[float] = []
    losses: list[float] = []
    for i in range(1, n):
        delta = closes[i] - closes[i - 1]
        gains.append(max(delta, 0.0))
        losses.append(max(-delta, 0.0))

    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    def rsi(ag: float, al: float) -> float:
        if al == 0.0:
            return 100.0 if ag > 0.0 else 50.0
        if ag == 0.0:
            return 0.0
        rs = ag / al
        return 100.0 - 100.0 / (1.0 + rs)

    out[period] = rsi(avg_gain, avg_loss)
    for i in range(period + 1, n):
        g = gains[i - 1]
        l = losses[i - 1]
        avg_gain = (avg_gain * (period - 1) + g) / period
        avg_loss = (avg_loss * (period - 1) + l) / period
        out[i] = rsi(avg_gain, avg_loss)
    return out


def wilder_atr(
    highs: list[float], lows: list[float], closes: list[float], period: int = PERIOD
) -> dict[int, float]:
    """Standard Wilder ATR. Returns {timestamp_index: atr} for valid positions."""
    n = len(closes)
    out: dict[int, float] = {}
    if n < period:
        return out

    tr: list[float] = [highs[0] - lows[0]]
    for i in range(1, n):
        tr.append(
            max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1]),
            )
        )

    atr = sum(tr[:period]) / period
    out[period - 1] = atr
    for i in range(period, n):
        atr = (atr * (period - 1) + tr[i]) / period
        out[i] = atr
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8030")
    ap.add_argument("--symbol", default="EURUSD")
    ap.add_argument("--timeframe", default="1D")
    ap.add_argument("--lookback", type=int, default=30)
    ap.add_argument("--tol", type=float, default=1e-6)
    args = ap.parse_args()

    qs = urllib.parse.urlencode(
        {"symbol": args.symbol, "timeframe": args.timeframe, "limit": 300}
    )
    candles_resp = http_get(args.base, f"/api/v1/market/candles?{qs}")
    candles = candles_resp["data"]["candles"]

    ind_qs = urllib.parse.urlencode(
        {"symbol": args.symbol, "timeframe": args.timeframe, "indicators": "rsi,atr"}
    )
    ind_resp = http_get(args.base, f"/api/v1/indicators?{ind_qs}")
    series = ind_resp["data"]["series"]

    def norm(t: str) -> str:
        return t[:10]

    times = [norm(c["t"]) for c in candles]
    closes = [float(c["c"]) for c in candles]
    highs = [float(c["h"]) for c in candles]
    lows = [float(c["l"]) for c in candles]

    rsi_calc = wilder_rsi(closes)
    atr_calc = wilder_atr(highs, lows, closes)

    def compare(label: str, api_key: str, calc: dict[int, float]) -> tuple[bool, float]:
        api_by_idx = {norm(row["t"]): float(row["v"]) for row in series[api_key]}
        pairs: list[tuple[float, float, str]] = []
        for i, calc_val in calc.items():
            t = times[i]
            if t in api_by_idx:
                pairs.append((calc_val, api_by_idx[t], t))
        pairs = pairs[-args.lookback :]
        if not pairs:
            print(f"[{label}] NO overlapping points to compare")
            return False, float("nan")
        errs = [abs(a - b) for a, b, _ in pairs]
        max_err = max(errs)
        mean_err = sum(errs) / len(errs)
        last_calc, last_api, last_t = pairs[-1]
        print(
            f"[{label}] compared {len(pairs)} overlapping bars | "
            f"max|Δ|={max_err:.3e} | mean|Δ|={mean_err:.3e} | "
            f"last {last_t}: api={last_api:.6f} calc={last_calc:.6f}"
        )
        return max_err <= args.tol, max_err

    rsi_ok, rsi_err = compare("RSI14", "rsi14", rsi_calc)
    atr_ok, atr_err = compare("ATR14", "atr14", atr_calc)

    print(f"\ntolerance = {args.tol:.0e}")
    if rsi_ok and atr_ok:
        print("RESULT: PASS — both indicators match independent Wilder implementation.")
        return 0
    print("RESULT: FAIL — indicator exceeds tolerance (defect).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
