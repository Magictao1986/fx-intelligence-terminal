"""Provider manager: mode selection, routing, capability matrix and health.

* ``DATA_MODE=demo``: only :class:`DemoProvider` is active; no real feed is mixed in.
* ``DATA_MODE=live``: demo provider is excluded entirely; public/keyed feeds are
  used and missing feeds degrade to ``UNAVAILABLE`` honestly.
"""

from __future__ import annotations

import logging
from typing import Any

from app.core.config import Settings, get_settings
from app.core.enums import DataStatus
from app.providers.base import CandleSeries, MarketDataProvider, Quote
from app.providers.cftc import CftcProvider
from app.providers.demo_provider import DemoProvider
from app.providers.dxy_provider import DxyProvider
from app.providers.fred import FREDProvider
from app.providers.frankfurter import FrankfurterProvider
from app.providers.gold_provider import GoldProvider
from app.providers.twelvedata import TwelveDataProvider

logger = logging.getLogger("fx_terminal.manager")


def _clean_error(message: str | None) -> str | None:
    """Collapse a provider failure to a single-line API-safe reason."""
    if not message:
        return None
    return str(message).splitlines()[0].strip()


class ProviderManager:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.market_providers: list[MarketDataProvider] = []
        self.fred = FREDProvider()
        self.cftc = CftcProvider()
        self._last_error: dict[str, str | None] = {}
        self._healthy: dict[str, bool] = {}
        self._last_check: dict[str, str] = {}
        self._build()

    def _build(self) -> None:
        if self.settings.is_demo:
            self.market_providers = [DemoProvider(seed=self.settings.demo_seed)]
            return

        # Live mode: demo is strictly excluded.
        # Priority: keyed intraday feed first, public reference feed second.
        td = TwelveDataProvider()
        providers: list[MarketDataProvider] = []
        if td.enabled:
            providers.append(td)
        providers.append(FrankfurterProvider())
        # DXY / XAUUSD are separate adapters over the same vendor symbols; they
        # never derive values from FX pairs.
        providers.append(DxyProvider(td))
        providers.append(GoldProvider(td))
        self.market_providers = providers

    # ------------------------------------------------------------------ #
    def market_provider_names(self) -> list[str]:
        return [p.name for p in self.market_providers]

    def providers_for_symbol(self, symbol: str) -> list[MarketDataProvider]:
        return [p for p in self.market_providers if symbol in p.get_symbols()]

    def provider_for_symbol(self, symbol: str) -> MarketDataProvider | None:
        providers = self.providers_for_symbol(symbol)
        return providers[0] if providers else None

    def _ordered_for_candles(self, symbol: str, timeframe: str) -> list[MarketDataProvider]:
        """Providers able to serve ``timeframe``, in preference order.

        Daily/weekly work goes to the bulk public reference feed: one request
        covers every pair, which keeps the free keyed quota for intraday work.
        Intraday goes to the keyed feed first, then the public fallback.
        """
        capable = [
            p for p in self.providers_for_symbol(symbol)
            if timeframe in p.capabilities().get("timeframes", [])
        ]
        if timeframe in ("1D", "1W"):
            capable.sort(key=lambda p: 0 if p.name == "frankfurter" else 1)
        else:
            capable.sort(key=lambda p: 0 if p.name == "twelvedata" else 1)
        return capable

    def capability_matrix(self) -> dict[str, dict[str, Any]]:
        """symbol -> merged {timeframes, native, aggregated, provider, status}."""
        matrix: dict[str, dict[str, Any]] = {}
        for provider in self.market_providers:
            caps = provider.capabilities()
            status = provider.status.value if isinstance(provider.status, DataStatus) else provider.status
            for symbol in caps.get("symbols", []):
                entry = matrix.get(symbol)
                if entry is None:
                    matrix[symbol] = {
                        "timeframes": list(caps.get("timeframes", [])),
                        "native": list(caps.get("native_timeframes", [])),
                        "aggregated": list(caps.get("aggregated_timeframes", [])),
                        "provider": provider.name,
                        "status": status,
                        "providers": [provider.name],
                        "statuses": {provider.name: status},
                    }
                else:
                    entry["timeframes"] = list(dict.fromkeys(
                        entry["timeframes"] + list(caps.get("timeframes", []))))
                    entry["native"] = list(dict.fromkeys(
                        entry["native"] + list(caps.get("native_timeframes", []))))
                    entry["aggregated"] = list(dict.fromkeys(
                        entry["aggregated"] + list(caps.get("aggregated_timeframes", []))))
                    entry["providers"].append(provider.name)
                    entry["statuses"][provider.name] = status
        # Cross-asset symbols with no active feed still appear as UNAVAILABLE.
        from app.core.enums import CROSS_ASSET
        for symbol in CROSS_ASSET:
            matrix.setdefault(symbol, {
                "timeframes": [], "native": [], "aggregated": [],
                "provider": None, "status": DataStatus.UNAVAILABLE.value,
                "providers": [], "statuses": {},
            })
        return matrix

    def get_quote(self, symbol: str) -> Quote | None:
        for provider in self.providers_for_symbol(symbol):
            try:
                quote = provider.get_quote(symbol)
            except Exception as exc:  # isolation: one provider must not crash the service
                self._last_error[provider.name] = f"{type(exc).__name__}: {exc}"
                logger.warning("provider %s quote failed: %s", provider.name, exc)
                continue
            if quote is not None:
                return quote
            error = _clean_error(getattr(provider, "last_error", None))
            if error:
                self._last_error[provider.name] = error
        return None

    def get_quotes(self, symbols: list[str]) -> list[Quote]:
        quotes: list[Quote] = []
        for symbol in symbols:
            quote = self.get_quote(symbol)
            if quote is not None:
                quotes.append(quote)
        return quotes

    def get_candles(self, symbol: str, timeframe: str, limit: int = 300) -> CandleSeries | None:
        for provider in self._ordered_for_candles(symbol, timeframe):
            try:
                series = provider.get_candles(symbol, timeframe, limit)
            except Exception as exc:
                self._last_error[provider.name] = f"{type(exc).__name__}: {exc}"
                logger.warning("provider %s candles failed: %s", provider.name, exc)
                continue
            if series is not None:
                return series
            error = _clean_error(getattr(provider, "last_error", None))
            if error:
                self._last_error[provider.name] = error
        return None

    def failure_reason(self, symbol: str) -> str | None:
        for provider in self.providers_for_symbol(symbol):
            reason = _clean_error(getattr(provider, "last_error", None))
            if reason:
                return f"{provider.name}: {reason}"
        return self._last_error.get("analysis")

    # ------------------------------------------------------------------ #
    def check_health(self) -> None:
        from app.core.envelope import utc_now_iso
        for provider in self.market_providers:
            try:
                self._healthy[provider.name] = provider.health_check()
                self._last_error[provider.name] = getattr(provider, "last_error", None)
                self._last_check[provider.name] = utc_now_iso()
            except Exception as exc:
                self._healthy[provider.name] = False
                self._last_error[provider.name] = f"{type(exc).__name__}: {exc}"
                self._last_check[provider.name] = utc_now_iso()

    def providers_status(self) -> list[dict[str, Any]]:
        self.check_health()
        rows: list[dict[str, Any]] = []
        for provider in self.market_providers:
            caps = provider.capabilities()
            rows.append({
                "name": provider.name,
                "display_name": provider.display_name,
                "enabled": True,
                "healthy": self._healthy.get(provider.name, False),
                "last_check": self._last_check.get(provider.name),
                "data_status": provider.status.value if isinstance(provider.status, DataStatus) else provider.status,
                "requires_api_key": provider.requires_api_key,
                "capabilities": caps,
                "limitations": provider.limitations(),
                "license_note": provider.license_note(),
                "last_error": _clean_error(self._last_error.get(provider.name)),
                **({"budget": provider.budget_status()}
                   if hasattr(provider, "budget_status") else {}),
            })
        # Macro providers surface in the same status list. A feed that has not
        # actually delivered usable data must report UNAVAILABLE (with the
        # failure reason in last_error) rather than claiming HISTORICAL.
        fred_healthy = self.fred.health_check() if self.fred.enabled else False
        rows.append({
            "name": self.fred.name,
            "display_name": self.fred.display_name,
            "enabled": self.fred.enabled,
            "healthy": fred_healthy,
            "last_check": self._last_check.get("fred"),
            "data_status": DataStatus.HISTORICAL.value if (self.fred.enabled and fred_healthy)
            else DataStatus.UNAVAILABLE.value,
            "requires_api_key": True,
            "capabilities": {"timeframes": [], "native_timeframes": [], "aggregated_timeframes": [],
                             "symbols": [], "realtime": False, "volume": False},
            "limitations": ["Macro series only", "API key required"],
            "license_note": "FRED terms apply; see stlouisfed.org",
            "last_error": _clean_error(self.fred.last_error),
        })

        cftc_report = self.cftc.get_report()
        cftc_ok = cftc_report["status"] != DataStatus.UNAVAILABLE.value
        cftc_error = None if cftc_ok else _clean_error(
            cftc_report.get("note") or self.cftc.last_error)
        rows.append({
            "name": self.cftc.name,
            "display_name": self.cftc.display_name,
            "enabled": True,
            "healthy": cftc_ok,
            "last_check": self._last_check.get("cftc"),
            "data_status": cftc_report["status"],
            "requires_api_key": False,
            "capabilities": {"timeframes": [], "native_timeframes": [], "aggregated_timeframes": [],
                             "symbols": [], "realtime": False, "volume": False},
            "limitations": ["Weekly legacy report", "Parse-dependent on vendor layout"],
            "license_note": "CFTC public data",
            "last_error": cftc_error,
        })
        return rows
