"""Quote orchestration: provider routing, TTL cache, unavailable enrichment."""

from __future__ import annotations

import logging
import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.enums import DataStatus, FOREX_PAIRS
from app.core.envelope import utc_now_iso
from app.db.models import Instrument
from app.providers.base import Provenance, Quote
from app.services.state import get_manager, get_settings

logger = logging.getLogger("fx_terminal.quotes")

DEFAULT_SYMBOLS = ["EURUSD", "GBPUSD", "USDJPY", "EURJPY", "GBPJPY", "AUDUSD", "USDCAD", "EURGBP"]


class QuoteService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.manager = get_manager()
        self.settings = get_settings()
        self._cache: dict[str, tuple[float, Quote]] = {}
        # The keyed free plan allows 8 credits/minute; keep quotes cached long
        # enough that dashboard polling never drains the quota.
        self._ttl = 5.0 if self.settings.is_demo else 60.0

    # ------------------------------------------------------------------ #
    def symbol_exists(self, symbol: str) -> bool:
        return self.session.scalar(select(Instrument).where(Instrument.symbol == symbol)) is not None

    def list_symbols(self, enabled_only: bool = True) -> list[str]:
        stmt = select(Instrument.symbol).order_by(Instrument.sort_order)
        if enabled_only:
            stmt = stmt.where(Instrument.enabled.is_(True))
        return list(self.session.scalars(stmt).all())

    @staticmethod
    def _unavailable(symbol: str, reason: str) -> Quote:
        prov = Provenance(
            symbol=symbol, provider="none", timeframe="1D", price_type="mid",
            status=DataStatus.UNAVAILABLE, is_simulated=False, is_aggregated=False,
            aggregated_from=None, source_timestamp=None, received_timestamp=utc_now_iso(),
            ohlc_construction=None, license=None, note=reason,
        )
        return Quote(
            symbol=symbol, price=None, bid=None, ask=None, mid=None, change=None,
            change_pct=None, provider="none", timeframe="1D", price_type="mid",
            status=DataStatus.UNAVAILABLE, is_simulated=False, is_aggregated=False,
            source_timestamp=None, received_timestamp=utc_now_iso(), note=reason, provenance=prov,
        )

    def _enrich_change(self, quote: Quote) -> Quote:
        """Fill change/change_pct from 1D candles when the provider omitted them."""
        if quote.change is not None or quote.price is None:
            return quote
        series = self.manager.get_candles(quote.symbol, "1D", 2)
        if series is None or len(series.candles) < 2:
            return quote
        prev, last = series.candles[-2], series.candles[-1]
        change = last.c - prev.c
        change_pct = (change / prev.c * 100.0) if prev.c else None
        quote.change = change
        quote.change_pct = change_pct
        return quote

    def get_quote(self, symbol: str) -> Quote:
        cached = self._cache.get(symbol)
        if cached and time.monotonic() - cached[0] < self._ttl:
            return cached[1]

        raw = self.manager.get_quote(symbol)
        if raw is None:
            provider = self.manager.provider_for_symbol(symbol)
            explain = getattr(provider, "unavailable_reason", None)
            reason = explain() if callable(explain) else None
            if not reason:
                reason = f"No available data feed for {symbol} on this install."
            if symbol in ("DXY", "XAUUSD") and "substitute" not in reason:
                reason = f"{reason} (no derived substitute is shown)"
            quote = self._unavailable(symbol, reason)
        else:
            quote = self._enrich_change(raw)

        self._cache[symbol] = (time.monotonic(), quote)
        return quote

    def get_quotes(self, symbols: list[str]) -> tuple[list[Quote], list[str]]:
        warnings: list[str] = []
        quotes: list[Quote] = []
        for symbol in symbols:
            quote = self.get_quote(symbol)
            if quote.status == DataStatus.UNAVAILABLE:
                warnings.append(f"{symbol}: {quote.note}")
                continue
            quotes.append(quote)
        return quotes, warnings

    def default_symbols(self) -> list[str]:
        available = set(self.list_symbols())
        return [s for s in DEFAULT_SYMBOLS if s in available] or FOREX_PAIRS[:8]
