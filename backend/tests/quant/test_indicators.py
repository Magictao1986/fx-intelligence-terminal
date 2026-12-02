"""Technical indicator tests (offline, fixed samples, hand-computed expectations)."""

import numpy as np
import pandas as pd
import pytest

from app.quant import compute_indicators


def _frame(close, high=None, low=None):
    n = len(close)
    idx = pd.date_range("2026-01-01", periods=n, freq="D", tz="UTC")
    high = high if high is not None else list(np.array(close) * 1.001)
    low = low if low is not None else list(np.array(close) * 0.999)
    return pd.DataFrame({"high": high, "low": low, "close": close}, index=idx)


def test_ema_hand_computed_first_values():
    from app.quant.indicators import _ema

    close = pd.Series([10.0, 11.0, 12.0, 13.0, 14.0])
    ema = _ema(close, 3)
    # Hand computation: seed = SMA(10,11,12) = 11; alpha = 2/(3+1) = 0.5.
    assert ema.iloc[2] == pytest.approx(11.0)
    assert ema.iloc[3] == pytest.approx(0.5 * 11.0 + 0.5 * 13.0)
    assert ema.iloc[4] == pytest.approx(0.5 * 12.0 + 0.5 * 14.0)
    # Warm-up dropped: first two entries are NaN, never filled with 0/previous.
    assert ema.iloc[:2].isna().all()


def test_sma_hand_computed_values():
    from app.quant.indicators import _sma

    close = pd.Series(list(range(1, 11)))  # 1..10
    sma = _sma(close, 3)
    assert sma.iloc[2] == pytest.approx(float(np.mean([1, 2, 3])))
    assert sma.iloc[3] == pytest.approx(float(np.mean([2, 3, 4])))
    assert sma.iloc[4] == pytest.approx(float(np.mean([3, 4, 5])))
    assert sma.iloc[:2].isna().all()


def test_rsi_all_up_is_100_all_down_is_0():
    up = list(np.linspace(100, 130, 30))
    up_result = compute_indicators(_frame(up), ["rsi"])
    assert up_result["rsi14"][-1]["v"] == pytest.approx(100.0)

    down = list(np.linspace(130, 100, 30))
    down_result = compute_indicators(_frame(down), ["rsi"])
    assert down_result["rsi14"][-1]["v"] == pytest.approx(0.0)


def test_macd_equals_ema_fast_minus_ema_slow():
    rng = np.random.default_rng(9)
    close = list(100.0 + np.cumsum(rng.normal(0, 0.5, 60)))
    result = compute_indicators(_frame(close), ["macd"])
    macd_group = result["macd"]

    # Independent EMA recursion in the test (seed = SMA of first n).
    def ema(prices, period):
        alpha = 2.0 / (period + 1.0)
        out = [np.nan] * len(prices)
        out[period - 1] = float(np.mean(prices[:period]))
        for t in range(period, len(prices)):
            out[t] = alpha * out[t - 1] + (1 - alpha) * prices[t]
        return out

    ema12 = ema(close, 12)
    ema26 = ema(close, 26)
    expected_macd = [ema12[t] - ema26[t] for t in range(len(close))]

    from app.quant.common import iso_z

    got = {rec["t"]: rec["v"] for rec in macd_group["macd"]}
    frame_index = _frame(close).index
    for t in range(25, len(close)):
        assert got[iso_z(frame_index[t])] == pytest.approx(expected_macd[t], abs=1e-9)

    # Histogram = MACD - signal at every record.
    macd_v = {r["t"]: r["v"] for r in macd_group["macd"]}
    sig_v = {r["t"]: r["v"] for r in macd_group["signal"]}
    hist_v = {r["t"]: r["v"] for r in macd_group["hist"]}
    for stamp in hist_v:
        assert hist_v[stamp] == pytest.approx(macd_v[stamp] - sig_v[stamp], abs=1e-9)


def test_bollinger_middle_equals_sma20():
    rng = np.random.default_rng(13)
    close = list(100.0 + np.cumsum(rng.normal(0, 0.3, 40)))
    result = compute_indicators(_frame(close), ["bb", "sma20"])
    middle = {r["t"]: r["v"] for r in result["bb20"]["middle"]}
    sma = {r["t"]: r["v"] for r in result["sma20"]}
    assert middle == pytest.approx(sma)
    upper = {r["t"]: r["v"] for r in result["bb20"]["upper"]}
    lower = {r["t"]: r["v"] for r in result["bb20"]["lower"]}
    for stamp in middle:
        assert upper[stamp] > middle[stamp] > lower[stamp]


def test_atr_hand_computed_last_value():
    n = 15
    tr = np.arange(1, n + 1, dtype=float)
    close = [10.0] * n
    high = [10.0 + t / 2.0 for t in tr]
    low = [10.0 - t / 2.0 for t in tr]
    result = compute_indicators(_frame(close, high, low), ["atr"])
    expected = ((float(np.mean(tr[:14])) * 13) + tr[14]) / 14.0
    assert result["atr14"][-1]["v"] == pytest.approx(expected, abs=1e-10)


def test_no_look_ahead_leakage_indicators():
    rng = np.random.default_rng(21)
    close = list(100.0 + np.cumsum(rng.normal(0, 0.4, 60)))
    frame = _frame(close)

    full = compute_indicators(frame, ["ema20", "rsi", "macd", "bb", "atr"])
    truncated = compute_indicators(frame.iloc[:40], ["ema20", "rsi", "macd", "bb", "atr"])

    for key in ("ema20", "rsi14", "atr14"):
        full_map = {r["t"]: r["v"] for r in full[key]}
        trunc_map = {r["t"]: r["v"] for r in truncated[key]}
        for stamp, value in trunc_map.items():
            assert full_map[stamp] == pytest.approx(value, abs=1e-12)

    for group in ("macd", "bb20"):
        for part in full[group]:
            full_map = {r["t"]: r["v"] for r in full[group][part]}
            trunc_map = {r["t"]: r["v"] for r in truncated[group][part]}
            for stamp, value in trunc_map.items():
                assert full_map[stamp] == pytest.approx(value, abs=1e-12)


def test_unknown_indicator_raises():
    with pytest.raises(ValueError):
        compute_indicators(_frame([100.0] * 30), ["stoch"])


def test_empty_frame_returns_empty_series_with_warning():
    result = compute_indicators(pd.DataFrame(), ["ema20", "macd"])
    assert result["ema20"] == []
    assert result["macd"] == {"macd": [], "signal": [], "hist": []}
    assert result["warnings"]
