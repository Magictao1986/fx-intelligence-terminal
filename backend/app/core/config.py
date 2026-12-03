"""Application configuration (pydantic-settings).

All settings are overridable via environment variables / `.env`. Secrets are
never logged and never exposed to the frontend.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Runtime mode: demo (simulated data only) | live (real public/keyed feeds).
    data_mode: Literal["demo", "live"] = Field(default="demo", alias="DATA_MODE")

    # Database. Defaults to a local SQLite file in WAL mode.
    database_url: str = Field(default="sqlite:///./data/fx.db", alias="DATABASE_URL")

    # Vendor credentials (optional; never sent to the frontend).
    twelvedata_api_key: str | None = Field(default=None, alias="TWELVE_DATA_API_KEY")
    fred_api_key: str | None = Field(default=None, alias="FRED_API_KEY")

    # Twelve Data free plan allows 8 API credits/minute (800/day).
    twelvedata_rpm: int = Field(default=8, ge=1, alias="TWELVEDATA_RPM")
    # Bounded wait for a credit; 28 pairs at 8/min need about 210 seconds.
    twelvedata_queue_timeout: float = Field(default=240.0, ge=1.0, alias="TWELVEDATA_QUEUE_TIMEOUT")
    # Local hard stop for the daily credit budget. Counter is persisted across
    # restarts; the vendor would otherwise be the only enforcement point.
    twelvedata_daily_limit: int = Field(default=800, ge=1, alias="TWELVEDATA_DAILY_LIMIT")
    twelvedata_budget_file: str = Field(
        default="data/twelvedata_usage.json", alias="TWELVEDATA_BUDGET_FILE"
    )

    # Network behaviour.
    http_timeout: float = Field(default=10.0, alias="HTTP_TIMEOUT")
    http_retries: int = Field(default=1, alias="HTTP_RETRIES")
    ws_push_interval: float = Field(default=5.0, alias="WS_PUSH_INTERVAL")
    dashboard_push_interval: float = Field(default=10.0, alias="DASHBOARD_PUSH_INTERVAL")

    # Demo provider determinism.
    demo_seed: int = Field(default=42, alias="DEMO_SEED")

    # Scheduler switch (disabled in tests).
    scheduler_enabled: bool = Field(default=True, alias="SCHEDULER_ENABLED")

    # Explicit local origins by default. LAN origins must be opted into.
    cors_origins: str = Field(
        default="http://localhost:8000,http://127.0.0.1:8000", alias="CORS_ORIGINS"
    )

    app_version: str = "1.0.0"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_demo(self) -> bool:
        return self.data_mode == "demo"


@lru_cache
def get_settings() -> Settings:
    return Settings()
