"""Correlation model tests (offline, fixed samples)."""

import numpy as np
import pandas as pd
import pytest

from app.quant import compute_correlation, compute_rolling_correlation


def _frame(cols: dict[str, np.ndarray]) -> pd.DataFrame:
    n = len(next(iter(cols.values())))
    idx = pd.date_range("2026-01-01", periods=n, freq="D", tz="UTC")
    return pd.DataFrame(cols, index=idx)


def test_perfect_positive_correlation_is_one():
    x = np.linspace(-1, 1, 60)
    frame = _frame({"A": x, "B": 2.0 * x + 1.0})
    result = compute_correlation(frame, window=60, method="pearson")
    assert result["matrix"][0][1] == pytest.approx(1.0, abs=1e-9)
    assert result["matrix"][1][0] == pytest.approx(1.0, abs=1e-9)
    assert result["matrix"][0][0] == 1.0


def test_perfect_negative_correlation_is_minus_one():
    x = np.linspace(-1, 1, 60)
    frame = _frame({"A": x, "B": -3.0 * x + 2.0})
    result = compute_correlation(frame, window=60, method="pearson")
    assert result["matrix"][0][1] == pytest.approx(-1.0, abs=1e-9)


def test_independent_series_correlation_near_zero():
    rng = np.random.default_rng(42)
    frame = _frame({"A": rng.normal(size=80), "B": rng.normal(size=80)})
    result = compute_correlation(frame, window=80, method="pearson")
    assert abs(result["matrix"][0][1]) < 0.3


def test_pairwise_missing_values_are_dropped():
    rng = np.random.default_rng(1)
    a = rng.normal(size=50)
    b = rng.normal(size=50)
    a[5] = np.nan
    b[10] = np.nan
    frame = _frame({"A": a, "B": b})
    result = compute_correlation(frame, window=50, method="pearson")

    mask = np.isfinite(a) & np.isfinite(b)
    expected = np.corrcoef(a[mask], b[mask])[0, 1]
    assert result["matrix"][0][1] == pytest.approx(expected, abs=1e-9)
    assert result["sample_size"] == int(mask.sum())


def test_spearman_monotonic_nonlinear_relation_is_one():
    x = np.linspace(0.1, 5.0, 60)
    frame = _frame({"A": x, "B": x ** 3})
    spearman = compute_correlation(frame, window=60, method="spearman")
    assert spearman["matrix"][0][1] == pytest.approx(1.0, abs=1e-9)
    # Pearson on the cubic relation is not exactly 1.
    pearson = compute_correlation(frame, window=60, method="pearson")
    assert pearson["matrix"][0][1] < 1.0 - 1e-6


def test_insufficient_overlap_returns_none_cell():
    a = np.full(60, np.nan)
    b = np.full(60, np.nan)
    a[:5] = np.random.default_rng(0).normal(size=5)
    b[:5] = np.random.default_rng(1).normal(size=5)
    frame = _frame({"A": a, "B": b})
    result = compute_correlation(frame, window=60, method="pearson")
    assert result["matrix"][0][1] is None


def test_rolling_correlation_length_and_warmup():
    rng = np.random.default_rng(3)
    idx = pd.date_range("2026-01-01", periods=40, freq="D", tz="UTC")
    a = pd.Series(rng.normal(size=40), index=idx)
    b = pd.Series(rng.normal(size=40), index=idx)
    rolling = compute_rolling_correlation(a, b, window=10)
    assert len(rolling) == 40
    assert rolling.iloc[:9].isna().all()
    assert rolling.iloc[9:].notna().all()


def test_window_validation_rejects_out_of_range():
    frame = _frame({"A": np.zeros(20), "B": np.zeros(20)})
    with pytest.raises(ValueError):
        compute_correlation(frame, window=5)
    with pytest.raises(ValueError):
        compute_correlation(frame, window=600)
    with pytest.raises(ValueError):
        compute_correlation(frame, window=100, method="kendall")


def test_note_states_log_returns():
    frame = _frame({"A": np.zeros(30), "B": np.zeros(30)})
    result = compute_correlation(frame)
    assert "log returns" in result["note"]
