"""Demo provider determinism and cross-rate consistency tests."""

from datetime import datetime

from app.providers.demo_provider import ALL_TIMEFRAMES, DemoProvider


def _parse(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ")


def test_demo_cross_consistency():
    p = DemoProvider(seed=42)
    eurusd = p.get_candles("EURUSD", "1D", 1500).candles
    usdjpy = p.get_candles("USDJPY", "1D", 1500).candles
    eurjpy = p.get_candles("EURJPY", "1D", 1500).candles
    for a, b, c in zip(eurusd, usdjpy, eurjpy):
        assert abs(a.c * b.c - c.c) / c.c < 1e-9


def test_demo_deterministic():
    p1 = DemoProvider(42)
    p2 = DemoProvider(42)
    assert p1.get_quote("EURUSD").price == p2.get_quote("EURUSD").price


def test_demo_all_timeframes():
    p = DemoProvider(42)
    for tf in ALL_TIMEFRAMES:
        series = p.get_candles("EURUSD", tf, 100)
        assert series is not None
        assert len(series.candles) == 100


def test_demo_simulated_flags():
    p = DemoProvider(42)
    q = p.get_quote("EURUSD")
    assert q.is_simulated is True
    assert q.status.value == "SIMULATED"
    assert q.provenance.is_simulated is True


def test_demo_daily_boundary():
    p = DemoProvider(42)
    bars = p.get_candles("EURUSD", "1D", 1500).candles
    assert bars
    for b in bars:
        dt = _parse(b.t)
        assert dt.hour == 0 and dt.minute == 0 and dt.second == 0


def test_demo_weekly_boundary():
    p = DemoProvider(42)
    bars = p.get_candles("EURUSD", "1W", 1500).candles
    assert bars
    for b in bars:
        dt = _parse(b.t)
        assert dt.weekday() == 0  # ISO Monday
        assert dt.hour == 0 and dt.minute == 0 and dt.second == 0


def test_demo_intraday_boundary():
    p = DemoProvider(42)
    checks = {
        "1h": lambda d: d.minute == 0 and d.second == 0,
        "4h": lambda d: d.minute == 0 and d.second == 0 and d.hour % 4 == 0,
    }
    for tf, ok in checks.items():
        bars = p.get_candles("EURUSD", tf, 200).candles
        assert bars
        for b in bars:
            assert ok(_parse(b.t)), (tf, b.t)


def test_demo_timestamps_deterministic():
    a = DemoProvider(42).get_candles("EURUSD", "1D", 1500).candles
    b = DemoProvider(42).get_candles("EURUSD", "1D", 1500).candles
    assert [x.t for x in a] == [x.t for x in b]
    assert [x.c for x in a] == [x.c for x in b]
