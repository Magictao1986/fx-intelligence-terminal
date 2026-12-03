"""Offline scheduling tests: bounded queue, no silent 28-pair drop."""
from app.core.config import Settings
from app.providers.twelvedata import TwelveDataProvider, _TokenBucket


class _Resp:
    status_code = 200
    def raise_for_status(self): pass
    def json(self): return {"values": [{"datetime": "2026-12-01T00:00:00Z", "open": 1, "high": 1, "low": 1, "close": 1}]}


class _Client:
    calls = 0
    def __init__(self, **kwargs): pass
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def get(self, url, params):
        type(self).calls += 1
        return _Resp()


def test_bucket_wait_is_bounded():
    bucket = _TokenBucket(1, 60)
    assert bucket.acquire(0)
    assert not bucket.acquire(.01)


def test_28_requests_are_queued_not_dropped(monkeypatch):
    import app.providers.twelvedata as mod
    monkeypatch.setattr(mod.httpx, "Client", _Client)
    _Client.calls = 0
    settings = Settings(DATA_MODE="live", TWELVE_DATA_API_KEY="test", TWELVEDATA_RPM=120,
                        TWELVEDATA_QUEUE_TIMEOUT=5)
    p = TwelveDataProvider()
    p._settings = settings
    p.api_key = "test"
    p._bucket = _TokenBucket(120, 60)
    from app.core.enums import FOREX_PAIRS
    for symbol in FOREX_PAIRS:
        assert p.get_candles(symbol, "1h", 2) is not None
    assert _Client.calls == 28


def test_stale_cache_is_marked_when_queue_times_out(monkeypatch):
    p = TwelveDataProvider()
    p.api_key = "test"
    p._settings = type("S", (), {"twelvedata_queue_timeout": .01, "twelvedata_rpm": 1})()
    p._cache["/quote?symbol=EUR/USD&timezone=UTC"] = (0, {"close": "1.1"})
    p._bucket._tokens = 0
    q = p.get_quote("EURUSD")
    assert q is not None
    assert "STALE CACHE" in q.note
    assert p.last_rate_limited is True
