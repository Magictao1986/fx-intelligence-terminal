"""Frankfurter provider normalization tests (offline, mocked upstream)."""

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


def test_frankfurter_weekly_aggregated(monkeypatch):
    p = FrankfurterProvider()
    daily = {"rates": {
        "2026-11-27": {"USD": 1.0900},
        "2026-11-28": {"USD": 1.0910},
        "2026-12-01": {"USD": 1.0907},
    }}
    monkeypatch.setattr(p, "_request", lambda path, params: daily)
    weekly = p.get_candles("EURUSD", "1W", 100)
    assert weekly is not None
    assert weekly.provenance.is_aggregated is True
    assert weekly.provenance.aggregated_from == "1D"
    assert weekly.provenance.status.value == "REFERENCE"


def test_frankfurter_failure_returns_none(monkeypatch):
    p = FrankfurterProvider()
    monkeypatch.setattr(p, "_request", lambda path, params: None)
    assert p.get_quote("EURUSD") is None
    assert p.get_candles("EURUSD", "1D") is None


def test_frankfurter_unsupported_timeframe(monkeypatch):
    p = FrankfurterProvider()
    monkeypatch.setattr(p, "_request", lambda path, params: None)
    assert p.get_candles("EURUSD", "1h") is None
