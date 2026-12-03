"""Frankfurter provider normalization tests (offline, mocked upstream)."""

from datetime import datetime, timezone

from app.providers.frankfurter import FrankfurterProvider


def test_frankfurter_quote_reference(monkeypatch):
    p = FrankfurterProvider()
    monkeypatch.setattr(
        p, "_request",
        lambda path, params: {"date": "2026-12-01", "rates": {"USD": 1.0907}},
    )
    q = p.get_quote("EURUSD")
    assert q is not None
    assert q.status.value == "REFERENCE"
    assert q.price == 1.0907
    assert q.source_timestamp == "2026-12-01T00:00:00Z"
    assert q.provenance.ohlc_construction == "flat"
    assert q.is_simulated is False
    assert q.bid is None and q.ask is None


def test_frankfurter_candles_flat(monkeypatch):
    p = FrankfurterProvider()
    daily = {"rates": {
        "2026-11-27": {"USD": 1.0900},
        "2026-11-28": {"USD": 1.0910},
        "2026-12-01": {"USD": 1.0907},
    }}
    monkeypatch.setattr(p, "_request", lambda path, params: daily)
    series = p.get_candles("EURUSD", "1D", 100)
    assert series is not None
    assert len(series.candles) == 3
    assert all(c.o == c.h == c.l == c.c for c in series.candles)
    assert all(c.v is None for c in series.candles)
    assert series.provenance.is_aggregated is False
    assert all(c.t.endswith("T00:00:00Z") for c in series.candles)


def test_frankfurter_weekly_aggregated(monkeypatch):
    p = FrankfurterProvider()
    daily = {"rates": {
        "2026-11-27": {"USD": 1.0900},
        "2026-11-28": {"USD": 1.0910},
        "2026-12-01": {"USD": 1.0907},
    }}
    monkeypatch.setattr(p, "_request", lambda path, params: daily)
    weekly = p._aggregate_weekly(p._timeseries("EURUSD", 100), now=datetime(2026, 12, 2, tzinfo=timezone.utc))
    assert weekly is not None
    assert len(weekly) == 1
    assert weekly[0].t == "2026-11-23T00:00:00Z"
    assert weekly[0].c == 1.0910
    # Aggregation provenance is attached by get_candles.
    monkeypatch.setattr(p, "_aggregate_weekly", lambda daily: weekly)
    series = p.get_candles("EURUSD", "1W", 10)
    assert series.provenance.is_aggregated is True
    assert series.provenance.aggregated_from == "1D"
    assert series.provenance.status.value == "REFERENCE"


def test_frankfurter_failure_returns_none(monkeypatch):
    p = FrankfurterProvider()
    monkeypatch.setattr(p, "_request", lambda path, params: None)
    assert p.get_quote("EURUSD") is None
    assert p.get_candles("EURUSD", "1D") is None


def test_frankfurter_unsupported_timeframe(monkeypatch):
    p = FrankfurterProvider()
    monkeypatch.setattr(p, "_request", lambda path, params: None)
    assert p.get_candles("EURUSD", "1h") is None


def test_weekly_excludes_in_progress_week_and_uses_monday_label():
    from app.providers.base import Candle
    daily = [Candle(t="2026-11-23T00:00:00Z", o=1, h=1, l=1, c=1, v=None),
             Candle(t="2026-11-27T00:00:00Z", o=2, h=2, l=2, c=2, v=None),
             Candle(t="2026-11-30T00:00:00Z", o=3, h=3, l=3, c=3, v=None)]
    weekly = FrankfurterProvider._aggregate_weekly(daily, now=datetime(2026, 12, 2, tzinfo=timezone.utc))
    assert len(weekly) == 1
    assert weekly[0].t == "2026-11-23T00:00:00Z"
    assert weekly[0].c == 2
