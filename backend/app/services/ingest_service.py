"""Scheduled ingest: periodic quote refresh + data-quality logging.

Failures are recorded in ``data_quality_logs`` only; they never take down the
service. The scheduler can be disabled (tests) via ``SCHEDULER_ENABLED=false``.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone

from apscheduler.schedulers.background import BackgroundScheduler
from sqlalchemy import select

from app.core.config import Settings
from app.db.models import DataQualityLog, MarketQuote
from app.services.state import get_manager, get_session_factory

logger = logging.getLogger("fx_terminal.ingest")


class IngestService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.scheduler: BackgroundScheduler | None = None
        self.manager = get_manager()

    # ------------------------------------------------------------------ #
    def log_quality(self, level: str, message: str, provider: str | None = None,
                    symbol: str | None = None, timeframe: str | None = None,
                    detail: dict | None = None) -> None:
        session = get_session_factory()()
        try:
            session.add(DataQualityLog(
                level=level, provider=provider, symbol=symbol, timeframe=timeframe,
                message=message, detail=detail, created_at=datetime.now(timezone.utc),
            ))
            session.commit()
        except Exception:
            session.rollback()
            logger.exception("failed to write data-quality log")
        finally:
            session.close()

    def _upsert_quote(self, quote) -> None:
        session = get_session_factory()()
        try:
            existing = session.scalar(select(MarketQuote).where(
                MarketQuote.symbol == quote.symbol,
                MarketQuote.timeframe == quote.timeframe,
                MarketQuote.provider == quote.provider))
            now = datetime.now(timezone.utc)
            if existing is None:
                session.add(MarketQuote(
                    symbol=quote.symbol, timeframe=quote.timeframe, provider=quote.provider,
                    bid=quote.bid, ask=quote.ask, mid=quote.mid, price=quote.price,
                    change=quote.change, change_pct=quote.change_pct, price_type=quote.price_type,
                    status=quote.status.value, is_simulated=quote.is_simulated,
                    is_aggregated=quote.is_aggregated, source_timestamp=quote.source_timestamp,
                    received_timestamp=now, note=quote.note,
                ))
            else:
                existing.bid = quote.bid
                existing.ask = quote.ask
                existing.mid = quote.mid
                existing.price = quote.price
                existing.change = quote.change
                existing.change_pct = quote.change_pct
                existing.status = quote.status.value
                existing.source_timestamp = quote.source_timestamp
                existing.received_timestamp = now
                existing.note = quote.note
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def refresh_quotes(self) -> None:
        from app.services.state import get_manager as _gm
        mgr = _gm()
        default_symbols = ["EURUSD", "GBPUSD", "USDJPY", "EURJPY", "GBPJPY", "AUDUSD", "USDCAD", "EURGBP"]
        for symbol in default_symbols:
            try:
                quote = mgr.get_quote(symbol)
                if quote is not None:
                    self._upsert_quote(quote)
            except Exception as exc:
                self.log_quality("ERROR", f"quote refresh failed: {exc}", provider=mgr.name if hasattr(mgr, "name") else None,
                                 symbol=symbol)

    def start(self) -> None:
        if not self.settings.scheduler_enabled:
            logger.info("scheduler disabled by settings")
            return
        self.scheduler = BackgroundScheduler(timezone="UTC")
        if self.settings.is_demo:
            self.scheduler.add_job(self.refresh_quotes, "interval",
                                   seconds=self.settings.ws_push_interval, id="demo_quotes")
        else:
            self.scheduler.add_job(self.refresh_quotes, "cron", hour=6, minute=0, id="public_quotes_daily")
        self.scheduler.start()
        logger.info("ingest scheduler started")

    def stop(self) -> None:
        if self.scheduler is not None:
            self.scheduler.shutdown(wait=False)
            self.scheduler = None
