"""SQLAlchemy 2.0 ORM models — 17 tables (ADR-0002, API_SPEC §2).

All timestamps are UTC. JSON columns use the portable SQLAlchemy `JSON` type so
the same schema runs on SQLite (default) and PostgreSQL.
"""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Integer, String, UniqueConstraint, JSON,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


# --------------------------------------------------------------------------- #
# 1. Instruments
# --------------------------------------------------------------------------- #
class Instrument(Base):
    __tablename__ = "instruments"

    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    kind: Mapped[str] = mapped_column(String(16), default="forex")
    base: Mapped[str | None] = mapped_column(String(8), nullable=True)
    quote: Mapped[str | None] = mapped_column(String(8), nullable=True)
    display_name: Mapped[str] = mapped_column(String(64))
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    canonical: Mapped[bool] = mapped_column(Boolean, default=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# --------------------------------------------------------------------------- #
# 2. Data providers
# --------------------------------------------------------------------------- #
class DataProvider(Base):
    __tablename__ = "data_providers"

    name: Mapped[str] = mapped_column(String(32), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(128))
    status: Mapped[str] = mapped_column(String(16), default="UNAVAILABLE")
    requires_api_key: Mapped[bool] = mapped_column(Boolean, default=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    capabilities: Mapped[dict] = mapped_column(JSON, default=dict)
    limitations: Mapped[list] = mapped_column(JSON, default=list)
    license_note: Mapped[str | None] = mapped_column(String(256), nullable=True)
    last_check: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_error: Mapped[str | None] = mapped_column(String(512), nullable=True)


# --------------------------------------------------------------------------- #
# 3. Market quotes (latest snapshot per symbol/timeframe/provider)
# --------------------------------------------------------------------------- #
class MarketQuote(Base):
    __tablename__ = "market_quotes"
    __table_args__ = (
        UniqueConstraint("symbol", "timeframe", "provider", name="uq_quote_symbol_tf_provider"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(8))
    provider: Mapped[str] = mapped_column(String(32))
    bid: Mapped[float | None] = mapped_column(Float, nullable=True)
    ask: Mapped[float | None] = mapped_column(Float, nullable=True)
    mid: Mapped[float | None] = mapped_column(Float, nullable=True)
    price: Mapped[float | None] = mapped_column(Float, nullable=True)
    change: Mapped[float | None] = mapped_column(Float, nullable=True)
    change_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    price_type: Mapped[str] = mapped_column(String(16), default="mid")
    status: Mapped[str] = mapped_column(String(16))
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    is_aggregated: Mapped[bool] = mapped_column(Boolean, default=False)
    source_timestamp: Mapped[str | None] = mapped_column(String(32), nullable=True)
    received_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    note: Mapped[str | None] = mapped_column(String(512), nullable=True)


# --------------------------------------------------------------------------- #
# 4. Market candles
# --------------------------------------------------------------------------- #
class MarketCandle(Base):
    __tablename__ = "market_candles"
    __table_args__ = (
        UniqueConstraint("symbol", "timeframe", "provider", "ts",
                         name="uq_candle_symbol_tf_provider_ts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(8), index=True)
    provider: Mapped[str] = mapped_column(String(32))
    ts: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    open: Mapped[float] = mapped_column(Float)
    high: Mapped[float] = mapped_column(Float)
    low: Mapped[float] = mapped_column(Float)
    close: Mapped[float] = mapped_column(Float)
    volume: Mapped[float | None] = mapped_column(Float, nullable=True)
    status: Mapped[str] = mapped_column(String(16))
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=False)
    is_aggregated: Mapped[bool] = mapped_column(Boolean, default=False)
    aggregated_from: Mapped[str | None] = mapped_column(String(8), nullable=True)
    source_timestamp: Mapped[str | None] = mapped_column(String(32), nullable=True)
    received_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# --------------------------------------------------------------------------- #
# 5. Currency strength results
# --------------------------------------------------------------------------- #
class CurrencyStrength(Base):
    __tablename__ = "currency_strength"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    timeframe: Mapped[str] = mapped_column(String(8), index=True)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    currency: Mapped[str] = mapped_column(String(8))
    strength: Mapped[float] = mapped_column(Float)
    rank: Mapped[int] = mapped_column(Integer)
    change: Mapped[float] = mapped_column(Float, default=0.0)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    sample_size: Mapped[int] = mapped_column(Integer, default=0)
    quality: Mapped[str] = mapped_column(String(16), default="OK")
    constraint_sum: Mapped[float] = mapped_column(Float, default=0.0)
    pairs_used: Mapped[int] = mapped_column(Integer, default=0)
    provider: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# --------------------------------------------------------------------------- #
# 6. Correlation results
# --------------------------------------------------------------------------- #
class CorrelationResult(Base):
    __tablename__ = "correlation_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbols: Mapped[list] = mapped_column(JSON)
    window: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(16))
    timeframe: Mapped[str] = mapped_column(String(8))
    matrix: Mapped[list] = mapped_column(JSON)
    sample_size: Mapped[int] = mapped_column(Integer, default=0)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    provider: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# --------------------------------------------------------------------------- #
# 7. Volatility results
# --------------------------------------------------------------------------- #
class VolatilityResult(Base):
    __tablename__ = "volatility_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(8))
    window: Mapped[int] = mapped_column(Integer)
    atr: Mapped[float | None] = mapped_column(Float, nullable=True)
    atr_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    hv_annualized: Mapped[float | None] = mapped_column(Float, nullable=True)
    hv_percentile: Mapped[float | None] = mapped_column(Float, nullable=True)
    rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    change: Mapped[float | None] = mapped_column(Float, nullable=True)
    sample_size: Mapped[int] = mapped_column(Integer, default=0)
    as_of: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    provider: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# --------------------------------------------------------------------------- #
# 8. Technical indicators
# --------------------------------------------------------------------------- #
class TechnicalIndicator(Base):
    __tablename__ = "technical_indicators"
    __table_args__ = (
        UniqueConstraint("symbol", "timeframe", "indicator",
                         name="uq_indicator_symbol_tf_indicator"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    timeframe: Mapped[str] = mapped_column(String(8))
    indicator: Mapped[str] = mapped_column(String(16))
    series: Mapped[dict] = mapped_column(JSON)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    provider: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))


# --------------------------------------------------------------------------- #
# 9. Macro series
# --------------------------------------------------------------------------- #
class MacroSeries(Base):
    __tablename__ = "macro_series"

    series_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(128))
    country: Mapped[str | None] = mapped_column(String(8), nullable=True)
    frequency: Mapped[str | None] = mapped_column(String(8), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="FRED")
    status: Mapped[str] = mapped_column(String(16), default="UNAVAILABLE")
    requires_api_key: Mapped[bool] = mapped_column(Boolean, default=True)
    last_observation_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    last_release_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    note: Mapped[str | None] = mapped_column(String(256), nullable=True)

    observations: Mapped[list[MacroObservation]] = relationship(
        back_populates="series", cascade="all, delete-orphan"
    )


# --------------------------------------------------------------------------- #
# 10. Macro observations
# --------------------------------------------------------------------------- #
class MacroObservation(Base):
    __tablename__ = "macro_observations"
    __table_args__ = (
        UniqueConstraint("series_id", "date", name="uq_obs_series_date"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    series_id: Mapped[str] = mapped_column(ForeignKey("macro_series.series_id", ondelete="CASCADE"))
    date: Mapped[str] = mapped_column(String(16))
    value: Mapped[float] = mapped_column(Float)
    release_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    is_revised: Mapped[bool] = mapped_column(Boolean, default=False)

    series: Mapped[MacroSeries] = relationship(back_populates="observations")


# --------------------------------------------------------------------------- #
# 11. COT positions
# --------------------------------------------------------------------------- #
class CotPosition(Base):
    __tablename__ = "cot_positions"
    __table_args__ = (
        UniqueConstraint("report_date", "currency", name="uq_cot_report_currency"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_date: Mapped[str] = mapped_column(String(16), index=True)
    release_date: Mapped[str | None] = mapped_column(String(16), nullable=True)
    currency: Mapped[str] = mapped_column(String(8))
    commercial_long: Mapped[int] = mapped_column(Integer, default=0)
    commercial_short: Mapped[int] = mapped_column(Integer, default=0)
    commercial_net: Mapped[int] = mapped_column(Integer, default=0)
    noncommercial_long: Mapped[int] = mapped_column(Integer, default=0)
    noncommercial_short: Mapped[int] = mapped_column(Integer, default=0)
    noncommercial_net: Mapped[int] = mapped_column(Integer, default=0)
    nonreportable_long: Mapped[int] = mapped_column(Integer, default=0)
    nonreportable_short: Mapped[int] = mapped_column(Integer, default=0)
    net_change_wow: Mapped[int | None] = mapped_column(Integer, nullable=True)
    net_percentile: Mapped[float | None] = mapped_column(Float, nullable=True)
    source: Mapped[str] = mapped_column(String(16), default="CFTC")
    status: Mapped[str] = mapped_column(String(16), default="UNAVAILABLE")


# --------------------------------------------------------------------------- #
# 12. Watchlists
# --------------------------------------------------------------------------- #
class Watchlist(Base):
    __tablename__ = "watchlists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(64))
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    items: Mapped[list[WatchlistItem]] = relationship(
        back_populates="watchlist", cascade="all, delete-orphan", order_by="WatchlistItem.sort_order"
    )


# --------------------------------------------------------------------------- #
# 13. Watchlist items
# --------------------------------------------------------------------------- #
class WatchlistItem(Base):
    __tablename__ = "watchlist_items"
    __table_args__ = (
        UniqueConstraint("watchlist_id", "symbol", name="uq_watch_symbol"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    watchlist_id: Mapped[int] = mapped_column(ForeignKey("watchlists.id", ondelete="CASCADE"))
    symbol: Mapped[str] = mapped_column(String(32))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

    watchlist: Mapped[Watchlist] = relationship(back_populates="items")


# --------------------------------------------------------------------------- #
# 14. Workspaces
# --------------------------------------------------------------------------- #
class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    layout_mode: Mapped[str] = mapped_column(String(16), default="terminal")
    layout_json: Mapped[dict] = mapped_column(JSON, default=dict)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# --------------------------------------------------------------------------- #
# 15. Workspace saved layouts
# --------------------------------------------------------------------------- #
class WorkspaceLayout(Base):
    __tablename__ = "workspace_layouts"
    __table_args__ = (
        UniqueConstraint("workspace_id", "layout_name", name="uq_ws_layout_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workspace_id: Mapped[str] = mapped_column(ForeignKey("workspaces.id", ondelete="CASCADE"))
    layout_name: Mapped[str] = mapped_column(String(64))
    layout_json: Mapped[dict] = mapped_column(JSON, default=dict)


# --------------------------------------------------------------------------- #
# 16. System settings
# --------------------------------------------------------------------------- #
class SystemSetting(Base):
    __tablename__ = "system_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value_json: Mapped[dict] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


# --------------------------------------------------------------------------- #
# 17. Data quality logs
# --------------------------------------------------------------------------- #
class DataQualityLog(Base):
    __tablename__ = "data_quality_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    level: Mapped[str] = mapped_column(String(16), default="WARNING")
    provider: Mapped[str | None] = mapped_column(String(32), nullable=True)
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    timeframe: Mapped[str | None] = mapped_column(String(8), nullable=True)
    message: Mapped[str] = mapped_column(String(512))
    detail: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
