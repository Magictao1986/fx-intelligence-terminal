"""Currency strength model tests (offline, fixed samples)."""

import numpy as np
import pandas as pd
import pytest

from app.quant import (
    CURRENCIES,
    build_strength_rows,
    compute_currency_strength,
)


def _frame(pairs: dict[str, float], periods: int = 1) -> pd.DataFrame:
    idx = pd.date_range("2026-01-01", periods=periods, freq="D", tz="UTC")
    return pd.DataFrame({p: [v] * periods for p, v in pairs.items()}, index=idx)


def test_three_pair_analytic_solution_recovers_true_strengths():
    # True strengths (sum = 0): EUR +0.02, USD -0.01, JPY -0.01, rest 0.
    pairs = {
        "EURUSD": 0.03,   # S_EUR - S_USD
        "USDJPY": 0.00,   # S_USD - S_JPY
        "EURJPY": 0.03,   # S_EUR - S_JPY
        "EURGBP": 0.02,   # S_EUR - S_GBP (connects the two components)
        "GBPCHF": 0.00,
        "GBPAUD": 0.00,
        "CHFAUD": 0.00,
    }
    result = compute_currency_strength(_frame(pairs))
    assert result["sample_size"] == 1
    assert result["quality"] == "LOW"  # 6 pairs -> LOW, not OK
    s = result["latest"]
    assert s["EUR"] == pytest.approx(0.02, abs=1e-9)
    assert s["USD"] == pytest.approx(-0.01, abs=1e-9)
    assert s["JPY"] == pytest.approx(-0.01, abs=1e-9)
    for cur in ("GBP", "CHF", "AUD"):
        assert s[cur] == pytest.approx(0.0, abs=1e-9)
    assert "CAD" not in s and "NZD" not in s
    assert set(result["unavailable_currencies"]) == {"CAD", "NZD"}


def test_constraint_sum_is_zero_for_every_timestamp():
    rng = np.random.default_rng(7)
    periods = 30
    idx = pd.date_range("2026-01-01", periods=periods, freq="D", tz="UTC")
    pair_grid = [
        "EURUSD", "EURGBP", "EURJPY", "EURCHF", "EURCAD", "EURAUD", "EURNZD",
        "GBPUSD", "GBPJPY", "GBPCHF", "GBPCAD", "GBPAUD", "GBPNZD",
    ]
    data = {p: rng.normal(0, 0.01, periods) for p in pair_grid}
    frame = pd.DataFrame(data, index=idx)

    result = compute_currency_strength(frame)
    assert result["sample_size"] == periods
    assert result["quality"] == "OK"
    sums = result["strengths"].sum(axis=1)
    assert np.all(np.abs(sums.to_numpy()) < 1e-9)
    assert abs(result["constraint_sum"]) < 1e-9


def test_zero_returns_yield_zero_strengths():
    pairs = {p: 0.0 for p in [
        "EURUSD", "EURGBP", "EURJPY", "EURCHF", "EURCAD", "EURAUD", "EURNZD",
        "GBPUSD", "GBPJPY", "GBPCHF", "GBPCAD", "GBPAUD", "GBPNZD",
    ]}
    result = compute_currency_strength(_frame(pairs, periods=3))
    for cur, value in result["latest"].items():
        assert value == pytest.approx(0.0, abs=1e-12)


def test_missing_pair_at_timestamp_is_skipped():
    idx = pd.date_range("2026-01-01", periods=2, freq="D", tz="UTC")
    pair_grid = [
        "EURUSD", "EURGBP", "EURJPY", "EURCHF", "EURCAD", "EURAUD", "EURNZD",
        "GBPUSD", "GBPJPY", "GBPCHF", "GBPCAD", "GBPAUD", "GBPNZD",
    ]
    data = {p: [0.01, 0.01] for p in pair_grid}
    data["EURUSD"] = [0.01, np.nan]  # missing on second timestamp
    frame = pd.DataFrame(data, index=idx)

    result = compute_currency_strength(frame)
    assert result["sample_size"] == 2
    assert result["pairs_used"] == len(pair_grid) - 1
    assert result["strengths"].notna().all().all()


def test_reverse_quote_consistency_sign_not_flipped():
    # Implied EURUSD log return = r_EURJPY - r_USDJPY = 0.02 - (-0.01) = 0.03,
    # so EUR must be stronger than USD after solving.
    pairs = {
        "EURJPY": 0.02,
        "USDJPY": -0.01,
        "GBPCHF": 0.0,
        "GBPAUD": 0.0,
        "CHFAUD": 0.0,
            "GBPJPY": 0.0, "USDJPY": 0.0,
        "NZDCAD": 0.0,
        "CADCHF": 0.0,
        "GBPJPY": 0.01, "USDJPY": 0.01,
    }
    result = compute_currency_strength(_frame(pairs))
    s = result["latest"]
    implied_eurusd = 0.02 - (-0.01)
    assert np.sign(s["EUR"] - s["USD"]) == np.sign(implied_eurusd)
    assert s["EUR"] > s["USD"]


def test_insufficient_pairs_not_solved_and_flagged():
    # Only 3 pairs: below the 6-pair solve threshold.
    result = compute_currency_strength(_frame({"EURUSD": 0.01, "USDJPY": 0.0, "EURJPY": 0.01}))
    assert result["sample_size"] == 0
    assert result["pairs_used"] == 0
    assert result["quality"] == "INSUFFICIENT"
    assert result["strengths"].empty
    assert result["latest"] == {}


def test_low_quality_below_twelve_pairs():
    pairs = {p: 0.005 for p in [
        "EURUSD", "EURGBP", "EURJPY", "EURCHF", "EURCAD", "EURAUD",
    ]}
    result = compute_currency_strength(_frame(pairs))
    assert result["quality"] == "LOW"
    assert result["sample_size"] == 1


def test_weights_pull_solution_toward_weighted_pair():
    # Inconsistent triangle: EURUSD=0.02, USDJPY=0.0, EURJPY=0.025.
    base_pairs = {
        "EURUSD": 0.02,
        "USDJPY": 0.00,
        "EURJPY": 0.025,
        "GBPCHF": 0.0,
        "GBPAUD": 0.0,
        "CHFAUD": 0.0,
            "GBPJPY": 0.0, "USDJPY": 0.0,
    }
    equal = compute_currency_strength(_frame(base_pairs))
    weights = pd.Series({"EURUSD": 100.0})
    weighted = compute_currency_strength(_frame(base_pairs), weights=weights)

    equal_gap = abs(equal["latest"]["EUR"] - equal["latest"]["USD"] - 0.02)
    weighted_gap = abs(weighted["latest"]["EUR"] - weighted["latest"]["USD"] - 0.02)
    assert weighted_gap < equal_gap


def test_no_look_ahead_leakage_strength():
    rng = np.random.default_rng(31)
    periods = 30
    idx = pd.date_range("2026-01-01", periods=periods, freq="D", tz="UTC")
    pair_grid = [
        "EURUSD", "EURGBP", "EURJPY", "EURCHF", "EURCAD", "EURAUD", "EURNZD",
        "GBPUSD", "GBPJPY", "GBPCHF", "GBPCAD", "GBPAUD", "GBPNZD",
    ]
    data = {p: rng.normal(0, 0.01, periods) for p in pair_grid}
    frame = pd.DataFrame(data, index=idx)

    full = compute_currency_strength(frame)
    truncated = compute_currency_strength(frame.iloc[:20])

    common = truncated["strengths"].index.intersection(full["strengths"].index)
    assert len(common) == 20
    for stamp in common:
        pd.testing.assert_series_equal(
            full["strengths"].loc[stamp],
            truncated["strengths"].loc[stamp],
            atol=1e-12,
        )


def test_build_strength_rows_keys_rank_and_change():
    idx = pd.date_range("2026-01-01", periods=2, freq="D", tz="UTC")
    prev = {"USD": -0.01, "EUR": 0.03, "GBP": 0.0, "JPY": 0.0,
            "CHF": 0.0, "CAD": 0.0, "AUD": -0.02, "NZD": 0.0}
    latest = {"USD": -0.01, "EUR": 0.04, "GBP": 0.0, "JPY": 0.0,
              "CHF": 0.0, "CAD": 0.0, "AUD": -0.03, "NZD": 0.0}
    strengths = pd.DataFrame([[prev[c] for c in CURRENCIES],
                             [latest[c] for c in CURRENCIES]],
                            index=idx, columns=CURRENCIES)
    extras = {"sample_size": 13, "quality": "OK", "pairs_used": 13}
    rows = build_strength_rows(strengths, extras)
    assert len(rows) == 8
    by_cur = {r["currency"]: r for r in rows}
    assert by_cur["EUR"]["rank"] == 1
    assert by_cur["AUD"]["rank"] == 8
    assert by_cur["EUR"]["change"] == pytest.approx(0.01)
    assert by_cur["USD"]["change"] == pytest.approx(0.0)
    assert by_cur["EUR"]["sample_size"] == 13
    assert by_cur["EUR"]["quality"] == "OK"
    assert 0.0 <= by_cur["EUR"]["confidence"] <= 1.0


def test_two_disconnected_components_are_unavailable_not_zero():
    # Component 1: USD/EUR/GBP/JPY. Component 2: CHF/CAD/AUD/NZD.
    pairs = {
        "EURUSD": .01, "EURGBP": .02, "EURJPY": .03, "GBPUSD": -.01,
        "GBPJPY": .01, "USDJPY": .02,
        "AUDCHF": .01, "CADCHF": .02, "AUDCAD": -.01,
        "NZDAUD": .01, "NZDCAD": .02, "NZDAUD": .01,
    }
    result = compute_currency_strength(_frame(pairs))
    assert result["sample_size"] == 1
    rows = {r["currency"]: r for r in build_strength_rows(
        result["strengths"], {"sample_size": result["sample_size"],
                              "pairs_used": result["pairs_used"], "quality": result["quality"]})}
    # Anchor is USD; only its component is identifiable.
    for cur in ("CHF", "CAD", "AUD", "NZD"):
        assert rows[cur]["strength"] is None
        assert rows[cur]["rank"] is None
        assert rows[cur]["available"] is False
        assert cur not in result["latest"]
    assert all(rows[c]["rank"] is not None for c in ("USD", "EUR", "GBP", "JPY"))


def test_single_isolated_currency_is_unavailable():
    pairs = {"EURUSD": .01, "EURGBP": .02, "EURJPY": .03, "GBPUSD": -.01,
             "GBPJPY": .01, "USDJPY": .02, "EURCHF": .01, "GBPCHF": .01}
    result = compute_currency_strength(_frame(pairs))
    assert result["unavailable_currencies"] == ["CAD", "AUD", "NZD"]
    assert result["active_currencies"] == ["USD", "EUR", "GBP", "JPY", "CHF"]


def test_partial_edge_keeps_component_but_reports_low_confidence():
    pairs = {"EURUSD": .01, "EURGBP": .02, "EURJPY": .03, "GBPUSD": -.01,
             "GBPJPY": .01, "USDJPY": .02, "EURCHF": .01, "USDCHF": -.01}
    result = compute_currency_strength(_frame(pairs))
    assert result["quality"] == "LOW"
    assert result["sample_size"] == 1
    assert result["active_pairs"] == 8


def test_change_is_suppressed_when_coverage_set_changes():
    """Same pair returns, one extra currency joins: no fake uniform delta."""
    pairs = ["EURUSD", "EURGBP", "EURJPY", "GBPUSD", "GBPJPY", "USDJPY",
             "EURCHF", "USDCHF"]
    idx = pd.date_range("2026-01-01", periods=2, freq="D", tz="UTC")
    first = {"EURUSD": .03, "EURGBP": .02, "EURJPY": .03,
             "GBPUSD": -.01, "GBPJPY": .01, "USDJPY": .02}
    second = dict(first, EURCHF=.025, USDCHF=-.005)
    frame = pd.DataFrame(
        [{p: first.get(p) for p in pairs}, {p: second.get(p) for p in pairs}],
        index=idx,
    )
    result = compute_currency_strength(frame)
    rows = {r["currency"]: r for r in build_strength_rows(
        result["strengths"], {"sample_size": result["sample_size"],
                              "pairs_used": result["pairs_used"],
                              "quality": result["quality"]})}

    # CHF only becomes identifiable in the second sample.
    assert rows["CHF"]["strength"] is not None
    for cur in ("USD", "EUR", "GBP", "JPY", "CHF"):
        assert rows[cur]["change"] is None, cur
        assert rows[cur]["change_comparable"] is False
        assert rows[cur]["change_reason"] == "COVERAGE_SET_CHANGED"


def test_change_stays_comparable_when_coverage_set_is_stable():
    pairs = ["EURUSD", "EURGBP", "EURJPY", "GBPUSD", "GBPJPY", "USDJPY"]
    idx = pd.date_range("2026-01-01", periods=2, freq="D", tz="UTC")
    frame = pd.DataFrame([
        {"EURUSD": .03, "EURGBP": .02, "EURJPY": .03, "GBPUSD": -.01, "GBPJPY": .01, "USDJPY": .02},
        {"EURUSD": .04, "EURGBP": .02, "EURJPY": .04, "GBPUSD": -.02, "GBPJPY": .00, "USDJPY": .02},
    ], index=idx)
    result = compute_currency_strength(frame)
    rows = {r["currency"]: r for r in build_strength_rows(
        result["strengths"], {"sample_size": result["sample_size"],
                              "pairs_used": result["pairs_used"],
                              "quality": result["quality"]})}
    available = {c: r for c, r in rows.items() if r["available"]}
    # Zero-sum re-centering spreads the move, but every delta is a real
    # comparison and the deltas sum to zero.
    assert rows["EUR"]["change"] is not None and rows["EUR"]["change"] > 0
    assert sum(r["change"] for r in available.values()) == pytest.approx(0.0, abs=1e-9)
    assert all(r["change_comparable"] is True for r in available.values())
    assert all(r["change_reason"] is None for r in available.values())


def test_first_sample_has_no_change_reason_no_previous():
    pairs = {"EURUSD": .03, "EURGBP": .02, "EURJPY": .03,
             "GBPUSD": -.01, "GBPJPY": .01, "USDJPY": .02}
    result = compute_currency_strength(_frame(pairs))
    rows = build_strength_rows(result["strengths"], {"sample_size": result["sample_size"],
                                                     "pairs_used": result["pairs_used"],
                                                     "quality": result["quality"]})
    assert all(r["change"] is None for r in rows)
    assert all(r["change_reason"] == "NO_PREVIOUS_SAMPLE" for r in rows if r["available"])
