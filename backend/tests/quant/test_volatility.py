"""Volatility model tests (offline, fixed samples)."""

import numpy as np
import pandas as pd
import pytest

from app.quant import annualization_factor, compute_volatility


def _candles(high, low, close, periods=None):
    n = len(close)
    idx = pd.date_range("2026-01-01", periods=n, freq="D", tz="UTC")
    return pd.DataFrame({"high": high, "low": low, "close": close}, index=idx)


def test_constant_price_atr_is_zero():
    n = 40
    frame = _candles([100.0] * n, [100.0] * n, [100.0] * n)
    blocks = compute_volatility({"EURUSD": frame}, window=20, timeframe="1D")
    assert len(blocks) == 1
    block = blocks[0]
    assert block["atr"] == pytest.approx(0.0, abs=1e-12)
    assert block["atr_pct"] == pytest.approx(0.0, abs=1e-12)


def test_atr_wilder_hand_computed_values():
    # TR_t = t+1 (1..30) by construction: H-L = tr, |H-C|=|L-C|=tr/2.
    n = 30
    tr = np.arange(1, n + 1, dtype=float)
    close = [10.0] * n
    high = [10.0 + t / 2.0 for t in tr]
    low = [10.0 - t / 2.0 for t in tr]
    frame = _candles(high, low, close)

    # Independent Wilder recursion computed by hand in the test.
    expected_atr = float(np.mean(tr[:14]))
    for t in range(14, n):
        expected_atr = (expected_atr * 13 + tr[t]) / 14.0

    blocks = compute_volatility({"EURUSD": frame}, window=20, timeframe="1D")
    assert blocks[0]["atr"] == pytest.approx(expected_atr, abs=1e-7)


def test_hv_uses_annualization_factor():
    rng = np.random.default_rng(11)
    log_ret = rng.normal(0.0005, 0.01, 30)
    close = 100.0 * np.exp(np.cumsum(log_ret))
    frame = _candles(close * 1.001, close * 0.999, close)

    blocks = compute_volatility({"EURUSD": frame}, window=20, timeframe="1h")
    block = blocks[0]

    expected_stdev = float(np.std(log_ret[-20:], ddof=1))
    expected_hv = expected_stdev * np.sqrt(annualization_factor("1h"))
    assert block["hv_annualized"] == pytest.approx(expected_hv, abs=1e-6)


def test_hv_percentile_none_when_history_short():
    n = 30
    close = np.linspace(100, 110, n)
    frame = _candles(close * 1.001, close * 0.999, close)
    blocks = compute_volatility({"EURUSD": frame}, window=20, timeframe="1D")
    # Only 10 HV observations -> below the 60-point percentile threshold.
    assert blocks[0]["hv_percentile"] is None


def test_cross_sectional_rank_lowest_is_one():
    rng = np.random.default_rng(5)
    quiet = 100.0 + np.cumsum(rng.normal(0, 0.001, 40))
    wild = 100.0 + np.cumsum(rng.normal(0, 0.02, 40))
    blocks = compute_volatility(
        {"QUIET": _candles(quiet * 1.001, quiet * 0.999, quiet),
         "WILD": _candles(wild * 1.01, wild * 0.99, wild)},
        window=20,
        timeframe="1D",
    )
    by_symbol = {b["symbol"]: b for b in blocks}
    assert by_symbol["QUIET"]["rank"] == 1
    assert by_symbol["WILD"]["rank"] == 2
    assert by_symbol["WILD"]["hv_annualized"] > by_symbol["QUIET"]["hv_annualized"]


def test_symbols_below_min_bars_are_omitted():
    short = _candles([100.0] * 10, [99.0] * 10, [100.0] * 10)
    blocks = compute_volatility({"SHORT": short}, window=20, timeframe="1D")
    assert blocks == []
