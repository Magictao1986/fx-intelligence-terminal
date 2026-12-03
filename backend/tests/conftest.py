"""Shared pytest fixtures: isolated temporary SQLite, offline app clients."""

from __future__ import annotations

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient


@pytest.fixture(autouse=True)
def _patch_network_health(monkeypatch):
    """Never perform real network health checks in tests."""
    from app.providers import cftc, frankfurter, fred, twelvedata
    frankfurter.FrankfurterProvider.health_check = lambda self: False
    cftc.CftcProvider.health_check = lambda self: False
    fred.FREDProvider.health_check = lambda self: False
    twelvedata.TwelveDataProvider.health_check = lambda self: False

    def _offline_cftc_report(self):
        self.last_error = "offline test: CFTC feed unreachable"
        return {
            "report_date": None, "release_date": None, "source": "CFTC",
            "status": "UNAVAILABLE", "items": [], "note": self.last_error,
        }

    cftc.CftcProvider.get_report = _offline_cftc_report


def _reset_runtime(db_path: str, mode: str, monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("SCHEDULER_ENABLED", "false")
    monkeypatch.setenv("DATA_MODE", mode)
    monkeypatch.setenv("DEMO_SEED", "42")
    # Tests must never inherit a developer's billable API credentials.
    monkeypatch.setenv("TWELVE_DATA_API_KEY", "")
    monkeypatch.setenv("FRED_API_KEY", "")

    from app.core.config import get_settings
    get_settings.cache_clear()

    from app.db import session as db_session
    db_session._engine = None
    db_session._SessionLocal = None

    from app.services import state
    state.reset_manager()


@pytest.fixture
def demo_env(tmp_path, monkeypatch):
    _reset_runtime(str(tmp_path / "fx.db"), "demo", monkeypatch)


async def _make_client(db_path: str, mode: str, monkeypatch, tmp_path):
    _reset_runtime(db_path, mode, monkeypatch)
    from app.main import create_app
    app = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac


@pytest_asyncio.fixture
async def client(demo_env, tmp_path, monkeypatch):
    async for ac in _make_client(str(tmp_path / "fx.db"), "demo", monkeypatch, tmp_path):
        yield ac


@pytest_asyncio.fixture
async def live_client(tmp_path, monkeypatch):
    async for ac in _make_client(str(tmp_path / "fx_live.db"), "live", monkeypatch, tmp_path):
        yield ac
