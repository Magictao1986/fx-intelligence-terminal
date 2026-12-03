"""Analysis orchestration: strength, correlation, volatility, indicators.

Reads candles through the provider manager, delegates pure computation to the
quant adapter, persists results to the analysis tables, and returns API-ready
payloads.
"""

from __future__ import annotations

import logging
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from typing import Any, Sequence

import numpy as np
import pandas as pd
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.enums import CURRENCIES, DataStatus, FOREX_PAIRS, weakest_status
from app.core.envelope import iso, utc_now_iso
from app.core.errors import InsufficientDataError, UnsupportedTimeframeError, ValidationError
from app.db.models import (
    CorrelationResult, CurrencyStrength, TechnicalIndicator, VolatilityResult,
)
from app.services import quant_adapter
from app.services.state import get_manager

logger = logging.getLogger("fx_terminal.analysis")

VALID_INDICATORS = {"ema20", "ema50", "ema100", "ema200", "sma20", "sma50", "sma200",
                    "rsi", "macd", "atr", "bb"}
DEFAULT_CORRELATION = ["EURUSD", "GBPUSD", "USDJPY", "EURJPY", "GBPJPY", "AUDUSD", "USDCAD", "EURGBP"]

# Currency strength is expensive on a free feed (28 pairs). Cache the finished
# payload briefly and collapse concurrent identical requests into one compute.
_STRENGTH_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}
_STRENGTH_LOCKS: dict[str, threading.Lock] = {}
_STRENGTH_CACHE_LOCK = threading.Lock()
_STRENGTH_TTL = 90.0


def _lock_for(key: str) -> threading.Lock:
    with _STRENGTH_CACHE_LOCK:
        return _STRENGTH_LOCKS.setdefault(key, threading.Lock())


class AnalysisService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.manager = get_manager()
        self.last_analysis_meta: dict[str, Any] = {}

    # ------------------------------------------------------------------ #
    def _close_frame(self, symbol: str, timeframe: str, limit: int = 300):
        series = self.manager.get_candles(symbol, timeframe, limit)
        if series is None or not series.candles:
            return None, None
        idx = pd.to_datetime([c.t for c in series.candles], utc=True)
        df = pd.DataFrame({
            "open": [c.o for c in series.candles],
            "high": [c.h for c in series.candles],
            "low": [c.l for c in series.candles],
            "close": [c.c for c in series.candles],
        }, index=idx)
        return df, series.provenance

    def _returns_frame(self, symbols: Sequence[str], timeframe: str, limit: int = 300):
        frames: dict[str, pd.Series] = {}
        provider_status: dict[str, DataStatus] = {}
        provider_names: set[str] = set()
        missing_reasons: dict[str, str] = {}
        stale_symbols: list[str] = []

        def fetch(symbol: str):
            return symbol, self._close_frame(symbol, timeframe, limit)

        # 28 sequential round-trips take ~30s on the public feed; fetch in
        # parallel so a cold page load stays usable.
        with ThreadPoolExecutor(max_workers=min(8, max(1, len(symbols)))) as pool:
            results = list(pool.map(fetch, symbols))

        for symbol, (df, prov) in results:
            if df is None:
                missing_reasons[symbol] = self.manager.failure_reason(symbol) or "NO_USABLE_CANDLES"
                continue
            frames[symbol] = np.log(df["close"] / df["close"].shift())
            provider_status[symbol] = DataStatus(prov.status)
            provider_names.add(prov.provider)
            if "STALE CACHE" in (prov.note or ""):
                stale_symbols.append(symbol)
        if not frames:
            returns = pd.DataFrame()
        else:
            returns = pd.DataFrame(frames).sort_index()
        coverage = {
            "status": "COMPLETE" if not missing_reasons and frames else "PARTIAL",
            "requested": len(symbols), "available": len(frames),
            "missing": sorted(missing_reasons), "missing_reasons": missing_reasons,
            "stale_symbols": sorted(stale_symbols),
            "sample_start": iso(returns.index[0]) if len(returns) else None,
            "sample_end": iso(returns.index[-1]) if len(returns) else None,
        }
        return returns, provider_status, provider_names, coverage

    def _ensure_supported(self, symbol: str, timeframe: str) -> dict[str, Any]:
        matrix = self.manager.capability_matrix()
        entry = matrix.get(symbol)
        if entry is None:
            raise UnsupportedTimeframeError(
                f"timeframe '{timeframe}' is not available for {symbol}",
                detail={"symbol": symbol, "timeframe": timeframe, "supported": []},
            )
        if timeframe not in entry["timeframes"]:
            raise UnsupportedTimeframeError(
                f"timeframe '{timeframe}' is not available for {symbol}",
                detail={"symbol": symbol, "timeframe": timeframe, "supported": entry["timeframes"]},
            )
        return entry

    # ------------------------------------------------------------------ #
    def currency_strength(self, timeframe: str = "1D") -> dict[str, Any]:
        key = f"{self.manager.settings.data_mode}:{timeframe}"
        cached = _STRENGTH_CACHE.get(key)
        if cached and time.monotonic() - cached[0] < _STRENGTH_TTL:
            return cached[1]
        with _lock_for(key):
            cached = _STRENGTH_CACHE.get(key)
            if cached and time.monotonic() - cached[0] < _STRENGTH_TTL:
                return cached[1]
            payload = self._compute_currency_strength(timeframe)
            _STRENGTH_CACHE[key] = (time.monotonic(), payload)
            return payload

    def _compute_currency_strength(self, timeframe: str) -> dict[str, Any]:
        self._ensure_supported("EURUSD", timeframe)
        returns, statuses, providers, coverage = self._returns_frame(FOREX_PAIRS, timeframe, 300)
        if returns.dropna(how="all").empty:
            raise InsufficientDataError("not enough candles to compute currency strength",
                                        detail={"timeframe": timeframe, "coverage": coverage})

        result = quant_adapter.compute_currency_strength(returns)
        extras = {"pairs_used": result["pairs_used"], "sample_size": result["sample_size"],
                  "quality": result["quality"]}
        if not result["sample_size"]:
            raise InsufficientDataError("currency graph is not identifiable",
                                        detail={"timeframe": timeframe, "coverage": coverage})
        rows = quant_adapter.build_strength_rows(result["strengths"], extras)
        active = [r["currency"] for r in rows if r.get("available", r["strength"] is not None)]
        unavailable = [c for c in CURRENCIES if c not in active]
        change_comparable = all(
            r.get("change_comparable", False) for r in rows if r["currency"] in active
        )
        coverage.update({
            "identifiable_currencies": active,
            "unidentifiable_currencies": unavailable,
            "currency_coverage": round(len(active) / len(CURRENCIES), 4),
            "complete_ranking": not unavailable,
            "change_comparable": change_comparable,
        })
        warnings = []
        if coverage["missing"]:
            warnings.append(f"PARTIAL_DATA: missing {len(coverage['missing'])}/{coverage['requested']} pairs")
        if unavailable:
            warnings.append("PARTIAL_SAMPLE: unidentifiable currencies: " + ", ".join(unavailable))
        if coverage["stale_symbols"]:
            warnings.append("STALE_CACHE: " + ", ".join(coverage["stale_symbols"]))
        if any(r.get("change_reason") == "COVERAGE_SET_CHANGED" for r in rows):
            warnings.append(
                "COVERAGE_CHANGED: identifiable currency set differs from the previous "
                "sample; change values are suppressed because they are not comparable"
            )
        status = weakest_status(list(statuses.values()))
        provider = next(iter(providers)) if len(providers) == 1 else "mixed"

        # Persist latest snapshot.
        self.session.execute(delete(CurrencyStrength).where(CurrencyStrength.timeframe == timeframe))
        now = datetime.now(timezone.utc)
        actual_as_of = result["strengths"].index[-1].to_pydatetime()
        for row in rows:
            if not row.get("available", row["strength"] is not None):
                continue  # existing snapshot schema requires numeric identifiable rows
            self.session.add(CurrencyStrength(
                timeframe=timeframe, as_of=actual_as_of, currency=row["currency"], strength=row["strength"],
                rank=row["rank"],
                # This legacy snapshot column is NOT NULL and is never read back
                # by the API; a suppressed change is stored as 0.0 here and the
                # API/UI remain the authoritative, nullable contract.
                change=row["change"] if row["change"] is not None else 0.0,
                confidence=row["confidence"],
                sample_size=row["sample_size"], quality=row["quality"],
                constraint_sum=result["constraint_sum"], pairs_used=result["pairs_used"],
                provider=provider, status=status.value, updated_at=now,
            ))
        self.session.commit()

        as_of = iso(actual_as_of)
        return {
            "timeframe": timeframe,
            "as_of": as_of,
            "method": "wls-log-return",
            "constraint": "sum(S)=0",
            "currencies": rows,
            "constraint_sum": round(result["constraint_sum"], 12),
            "pairs_used": result["pairs_used"],
            "updated_at": utc_now_iso(),
            "source": {"provider": provider, "status": status.value},
            "coverage": coverage,
            "warnings": warnings,
        }

    # ------------------------------------------------------------------ #
    def correlation(self, symbols: list[str], window: int = 100, method: str = "pearson",
                    timeframe: str = "1D") -> dict[str, Any]:
        if not (2 <= len(symbols) <= 12):
            raise ValidationError("symbols must contain 2 to 12 symbols",
                                  detail={"symbols": symbols})
        if method not in ("pearson", "spearman"):
            raise ValidationError("method must be pearson or spearman", detail={"method": method})
        if not (10 <= window <= 500):
            raise ValidationError("window must be between 10 and 500", detail={"window": window})

        for symbol in symbols:
            self._ensure_supported(symbol, timeframe)

        returns, statuses, providers, coverage = self._returns_frame(symbols, timeframe, max(window + 30, 120))
        if returns.dropna(how="all").empty:
            raise InsufficientDataError("not enough candles for correlation",
                                        detail={"symbols": symbols})

        result = quant_adapter.compute_correlation(returns, window=window, method=method)
        result["timeframe"] = timeframe
        result["coverage"] = coverage
        status = weakest_status(list(statuses.values()))
        provider = next(iter(providers)) if len(providers) == 1 else "mixed"

        self.session.add(CorrelationResult(
            symbols=symbols, window=window, method=method, timeframe=timeframe,
            matrix=result["matrix"], sample_size=result["sample_size"],
            as_of=datetime.now(timezone.utc), provider=provider, status=status.value,
            created_at=datetime.now(timezone.utc),
        ))
        self.session.commit()
        return result

    # ------------------------------------------------------------------ #
    def volatility(self, timeframe: str = "1D", window: int = 20) -> list[dict[str, Any]]:
        symbols = [s for s in FOREX_PAIRS if self.manager.provider_for_symbol(s) is not None]
        candles: dict[str, pd.DataFrame] = {}
        statuses: list[DataStatus] = []
        missing_reasons: dict[str, str] = {}
        stale_symbols: list[str] = []
        provider = "mixed"
        provider_names: set[str] = set()
        for symbol in symbols:
            df, prov = self._close_frame(symbol, timeframe, max(window + 60, 120))
            if df is not None:
                candles[symbol] = df
                statuses.append(DataStatus(prov.status))
                provider_names.add(prov.provider)
                if "STALE CACHE" in (prov.note or ""):
                    stale_symbols.append(symbol)
            else:
                missing_reasons[symbol] = self.manager.failure_reason(symbol) or "NO_USABLE_CANDLES"
        coverage = {
            "status": "COMPLETE" if not missing_reasons and candles else "PARTIAL",
            "requested": len(symbols), "available": len(candles),
            "missing": sorted(missing_reasons), "missing_reasons": missing_reasons,
            "stale_symbols": sorted(stale_symbols),
            "sample_start": iso(min((df.index[0] for df in candles.values()), default=None)),
            "sample_end": iso(max((df.index[-1] for df in candles.values()), default=None)),
        }
        warnings = []
        if missing_reasons:
            warnings.append(f"PARTIAL_DATA: missing {len(missing_reasons)}/{len(symbols)} symbols")
        if stale_symbols:
            warnings.append("STALE_CACHE: " + ", ".join(sorted(stale_symbols)))
        self.last_analysis_meta = {"coverage": coverage, "warnings": warnings}
        if not candles:
            return []

        rows = quant_adapter.compute_volatility(candles, window=window, timeframe=timeframe)
        status = weakest_status(statuses)
        provider = next(iter(provider_names)) if len(provider_names) == 1 else "mixed"

        self.session.execute(delete(VolatilityResult).where(VolatilityResult.timeframe == timeframe))
        now = datetime.now(timezone.utc)
        for row in rows:
            self.session.add(VolatilityResult(
                symbol=row["symbol"], timeframe=timeframe, window=window, atr=row["atr"],
                atr_pct=row["atr_pct"], hv_annualized=row["hv_annualized"],
                hv_percentile=row["hv_percentile"], rank=row["rank"], change=row["change"],
                sample_size=row["sample_size"], as_of=now, provider=provider,
                status=status.value, created_at=now,
            ))
        self.session.commit()

        for row in rows:
            row["status"] = status.value
            row["provider"] = provider
        return rows

    # ------------------------------------------------------------------ #
    def indicators(self, symbol: str, timeframe: str, keys: list[str]) -> dict[str, Any]:
        unknown = [k for k in keys if k not in VALID_INDICATORS]
        if unknown:
            raise ValidationError(f"unknown indicator(s): {', '.join(unknown)}",
                                  detail={"unknown": unknown, "valid": sorted(VALID_INDICATORS)})
        self._ensure_supported(symbol, timeframe)

        df, prov = self._close_frame(symbol, timeframe, 300)
        if df is None or len(df) < 30:
            raise InsufficientDataError("not enough bars for indicators",
                                        detail={"symbol": symbol, "bars": 0 if df is None else len(df)})

        series = quant_adapter.compute_indicators(df, keys)
        warnings: list[str] = []
        for key, value in list(series.items()):
            empty = (isinstance(value, dict) and all(not v for v in value.values())) or not value
            if empty:
                warnings.append(f"{key}: insufficient bars")
                series.pop(key)

        prov_out = prov.to_dict() if prov else None
        self.session.execute(delete(TechnicalIndicator).where(
            TechnicalIndicator.symbol == symbol, TechnicalIndicator.timeframe == timeframe))
        now = datetime.now(timezone.utc)
        for ind, payload in series.items():
            self.session.add(TechnicalIndicator(
                symbol=symbol, timeframe=timeframe, indicator=ind, series=payload,
                computed_at=now, provider=prov.provider, status=prov.status.value,
            ))
        self.session.commit()

        return {"symbol": symbol, "timeframe": timeframe, "series": series,
                "provenance": prov_out, "warnings": warnings}
