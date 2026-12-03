"""Offline scheduling tests: bounded queue, no silent 28-pair drop."""

import threading

from app.core.config import Settings
from app.providers.twelvedata import TwelveDataProvider, _DailyBudget, _RateLimiter


class _Resp:
    status_code = 200

    def raise_for_status(self):
        pass

    def json(self):
        return {"values": [{"datetime": "2026-12-01T00:00:00Z", "open": 1, "high": 1,
                            "low": 1, "close": 1}]}


class _Client:
    calls = 0

    def __init__(self, **kwargs):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def get(self, url, params):
        type(self).calls += 1
        return _Resp()


class _FakeClock:
    """Deterministic virtual clock; sleeping advances time instead of blocking."""

    def __init__(self, start: float = 0.0) -> None:
        self.now = float(start)
        self.sleeps: list[float] = []
        self._lock = threading.Lock()

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        with self._lock:
            self.sleeps.append(seconds)
            self.now += seconds

    def limiter(self, limit: int, window: float) -> _RateLimiter:
        return _RateLimiter(limit, window, clock=self, sleeper=self.sleep)


def _provider(tmp_path, monkeypatch, credits: int = 1000) -> TwelveDataProvider:
    import app.providers.twelvedata as mod

    monkeypatch.setattr(mod.httpx, "Client", _Client)
    _Client.calls = 0
    settings = Settings(DATA_MODE="live", TWELVE_DATA_API_KEY="test",
                        TWELVEDATA_RPM=120, TWELVEDATA_QUEUE_TIMEOUT=5,
                        TWELVEDATA_BUDGET_FILE=str(tmp_path / "usage.json"),
                        TWELVEDATA_DAILY_LIMIT=credits)
    p = TwelveDataProvider()
    p._settings = settings
    p.api_key = "test"
    p._limiter = _RateLimiter(120, 60)
    p._budget = _DailyBudget(settings.twelvedata_daily_limit, settings.twelvedata_budget_file)
    return p


def test_28_requests_are_queued_not_dropped(tmp_path, monkeypatch):
    p = _provider(tmp_path, monkeypatch)
    from app.core.enums import FOREX_PAIRS

    for symbol in FOREX_PAIRS:
        assert p.get_candles(symbol, "1h", 2) is not None
    assert _Client.calls == 28
    assert p.budget_status()["used"] == 28


def test_repeat_cold_request_hits_cache_without_extra_credit(tmp_path, monkeypatch):
    p = _provider(tmp_path, monkeypatch)
    assert p.get_candles("EURUSD", "1h", 2) is not None
    assert p.get_candles("EURUSD", "1h", 2) is not None
    assert _Client.calls == 1
    assert p.budget_status()["used"] == 1


def test_stale_cache_is_marked_when_queue_times_out(tmp_path, monkeypatch):
    p = _provider(tmp_path, monkeypatch)
    p._settings = type("S", (), {"twelvedata_queue_timeout": 0.01, "twelvedata_rpm": 1})()
    p._cache["/quote?symbol=EUR/USD&timezone=UTC"] = (0, {"close": "1.1"})
    p._limiter = _RateLimiter(1, 60)
    assert p._limiter.acquire(0)
    q = p.get_quote("EURUSD")
    assert q is not None
    assert "STALE CACHE" in q.note
    assert p.last_rate_limited is True
    assert _Client.calls == 0
