"""Shared runtime state: provider manager singleton."""

from __future__ import annotations

from app.core.config import Settings, get_settings as _load_settings
from app.db.session import get_session_factory as _db_session_factory
from app.providers.manager import ProviderManager

_manager: ProviderManager | None = None
_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = _load_settings()
    return _settings


def get_manager() -> ProviderManager:
    global _manager
    if _manager is None:
        _manager = ProviderManager(get_settings())
    return _manager


def get_session_factory():
    return _db_session_factory()


def reset_manager() -> None:
    """Test helper: drop cached manager/settings so env changes take effect."""
    global _manager, _settings
    _manager = None
    _settings = None
