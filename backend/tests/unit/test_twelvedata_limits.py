"""Strict 8/minute limiter, Retry-After cooldown and local daily budget."""

from datetime import datetime, timedelta, timezone

import pytest

from app.core.config import Settings
from app.providers.twelvedata import TwelveDataProvider, _DailyBudget, _RateLimiter
from tests.unit.test_twelvedata_scheduling import _FakeClock


def _window_counts(times: list[float], window: float = 60.0) -> list[int]:
    """Number of calls inside ``(t - window, t]`` for every call time ``t``."""
    return [sum(1 for other in times if t - window < other <= t) for t in times]


def test_strict_sliding_window_never_exceeds_eight_per_minute():
    clock = _FakeClock()
    limiter = clock.limiter(8, 60.0)
    times: list[float] = []
    for _ in range(20):
        assert limiter.acquire(1000)
        times.append(clock.now)

    assert max(_window_counts(times)) <= 8
    # The 9th call must wait for the oldest of the first eight to age out.
    assert times[8] - times[0] == pytest.approx(60.0)
    # Old token-bucket behaviour allowed the 9th call at 7.5s.
    assert times[8] > 59.9


def test_acquire_times_out_without_consuming_a_slot():
    clock = _FakeClock()
    limiter = clock.limiter(1, 60.0)
    assert limiter.acquire(0)
    assert not limiter.acquire(5.0)
    assert clock.now == pytest.approx(5.0)
    # Slot is still occupied by the first call and frees up only at 60s.
    assert limiter.acquire(60.0)
    assert clock.now == pytest.approx(60.0)


def test_retry_after_cooldown_is_not_shortened_by_next_acquire():
    clock = _FakeClock()
    limiter = clock.limiter(8, 60.0)
    assert limiter.acquire(0)
    limiter.block_for(60.0)
    assert limiter.blocked_for == pytest.approx(60.0)
    assert limiter.acquire(300.0)
    # Previously the stamp was rewritten and the wait collapsed to ~7.5s.
    assert clock.now >= 60.0


def test_retry_after_cooldown_expires_at_the_right_time():
    clock = _FakeClock()
    limiter = clock.limiter(8, 60.0)
    limiter.block_for(30.0)
    assert not limiter.acquire(10.0)
    assert clock.now == pytest.approx(10.0)
    assert limiter.acquire(30.0)
    assert clock.now == pytest.approx(30.0)


class _Resp429:
    status_code = 429
    headers = {"retry-after": "60"}

    def raise_for_status(self):
        raise AssertionError("429 must be handled before raise_for_status")


class _RespOK:
    status_code = 200

    def raise_for_status(self):
        pass

    def json(self):
        return {"close": "1.1000", "datetime": "2026-12-02T00:00:00Z"}


class _Client429ThenOK:
    """First call returns 429, later calls succeed; records virtual call times."""

    def __init__(self, clock: _FakeClock) -> None:
        self.clock = clock
        self.calls: list[float] = []
        self.responses = [_Resp429(), _RespOK()]

    def __call__(self, **kwargs):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def get(self, url, params):
        self.calls.append(self.clock.now)
        return self.responses[min(len(self.calls) - 1, len(self.responses) - 1)]


def test_429_retry_after_delays_the_next_upstream_call(tmp_path, monkeypatch):
    import app.providers.twelvedata as mod

    clock = _FakeClock()
    fake = _Client429ThenOK(clock)
    monkeypatch.setattr(mod.httpx, "Client", fake)
    settings = Settings(DATA_MODE="live", TWELVE_DATA_API_KEY="test",
                        TWELVEDATA_RPM=8, TWELVEDATA_QUEUE_TIMEOUT=300,
                        TWELVEDATA_BUDGET_FILE=str(tmp_path / "usage.json"))
    p = TwelveDataProvider()
    p._settings = settings
    p.api_key = "test"
    p._limiter = clock.limiter(8, 60.0)
    p._budget = _DailyBudget(settings.twelvedata_daily_limit, settings.twelvedata_budget_file)

    # First call is rejected with 429 and no cache exists, so it degrades.
    assert p.get_quote("EURUSD") is None
    assert p.last_rate_limited is True
    # The next call must wait out the full Retry-After window.
    assert p.get_quote("GBPUSD") is not None
    assert len(fake.calls) == 2
    assert fake.calls[1] - fake.calls[0] >= 60.0


def _utc(year: int, month: int, day: int) -> datetime:
    return datetime(year, month, day, 12, 0, tzinfo=timezone.utc)


def test_daily_budget_blocks_after_limit_and_persists(tmp_path):
    path = tmp_path / "usage.json"
    budget = _DailyBudget(3, path, clock=lambda: _utc(2026, 12, 3))
    for _ in range(3):
        assert budget.can_spend()
        budget.spend()
    assert not budget.can_spend()
    assert budget.status() == {"day": "2026-12-03", "limit": 3, "used": 3, "remaining": 0}

    # A restarted process must not reset the counter within the same UTC day.
    restarted = _DailyBudget(3, path, clock=lambda: _utc(2026, 12, 3))
    assert restarted.used == 3
    assert not restarted.can_spend()


def test_daily_budget_resets_on_new_utc_day(tmp_path):
    path = tmp_path / "usage.json"
    day1 = {"now": _utc(2026, 12, 3)}
    budget = _DailyBudget(2, path, clock=lambda: day1["now"])
    budget.spend(2)
    assert not budget.can_spend()
    day1["now"] = day1["now"] + timedelta(days=1)
    assert budget.can_spend()
    assert budget.status()["used"] == 0


def test_exhausted_daily_budget_skips_upstream_and_serves_stale(tmp_path, monkeypatch):
    import app.providers.twelvedata as mod

    class _Exploding:
        def __init__(self, **kwargs):
            raise AssertionError("no upstream call allowed once the budget is spent")

    monkeypatch.setattr(mod.httpx, "Client", _Exploding)
    settings = Settings(DATA_MODE="live", TWELVE_DATA_API_KEY="test",
                        TWELVEDATA_BUDGET_FILE=str(tmp_path / "usage.json"),
                        TWELVEDATA_DAILY_LIMIT=1)
    p = TwelveDataProvider()
    p._settings = settings
    p.api_key = "test"
    p._budget = _DailyBudget(1, settings.twelvedata_budget_file)
    p._budget.spend(1)
    p._cache["/quote?symbol=EUR/USD&timezone=UTC"] = (0, {"close": "1.1000"})

    quote = p.get_quote("EURUSD")
    assert quote is not None
    assert "STALE CACHE" in quote.note
    assert p.last_budget_exhausted is True
    assert "daily budget exhausted" in (p.last_error or "")

    p._cache.clear()
    assert p.get_quote("EURUSD") is None
