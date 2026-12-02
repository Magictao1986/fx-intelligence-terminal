"""FRED macro series provider.

Without ``FRED_API_KEY`` every series reports ``UNAVAILABLE`` with an explanatory
note and an empty observation list — no values are fabricated.
"""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.enums import DataStatus
from app.core.envelope import utc_now_iso

logger = logging.getLogger("fx_terminal.providers.fred")

BASE_URL = "https://api.stlouisfed.org/fred"

# Registry of supported series (series_id -> metadata).
# Covers CPI, PCE, nonfarm payrolls, unemployment, policy / funding rates,
# Treasury yields, GDP, and selected major-bank policy rates.
SERIES_REGISTRY: list[dict[str, Any]] = [
    {"series_id": "CPIAUCSL", "name": "US CPI (all items, urban consumers)", "country": "US",
     "frequency": "M", "unit": "index", "category": "inflation", "source": "FRED"},
    {"series_id": "PCEPI", "name": "US PCE Price Index", "country": "US",
     "frequency": "M", "unit": "index", "category": "inflation", "source": "FRED"},
    {"series_id": "PAYEMS", "name": "US Nonfarm Payroll Employment", "country": "US",
     "frequency": "M", "unit": "thousands of persons", "category": "employment", "source": "FRED"},
    {"series_id": "UNRATE", "name": "US Unemployment Rate", "country": "US",
     "frequency": "M", "unit": "percent", "category": "employment", "source": "FRED"},
    {"series_id": "FEDFUNDS", "name": "US Federal Funds Rate (monthly avg)", "country": "US",
     "frequency": "M", "unit": "percent", "category": "policy_rate", "source": "FRED"},
    {"series_id": "DFF", "name": "US Effective Federal Funds Rate", "country": "US",
     "frequency": "D", "unit": "percent", "category": "policy_rate", "source": "FRED"},
    {"series_id": "GDP", "name": "US Gross Domestic Product", "country": "US",
     "frequency": "Q", "unit": "USD billions", "category": "growth", "source": "FRED"},
    {"series_id": "DGS10", "name": "US 10-Year Treasury Yield", "country": "US",
     "frequency": "D", "unit": "percent", "category": "yield", "source": "FRED"},
    {"series_id": "DGS2", "name": "US 2-Year Treasury Yield", "country": "US",
     "frequency": "D", "unit": "percent", "category": "yield", "source": "FRED"},
    {"series_id": "ECBDFR", "name": "ECB Deposit Facility Rate", "country": "EA",
     "frequency": "D", "unit": "percent", "category": "policy_rate", "source": "FRED"},
    {"series_id": "IRSTCB01GBM156N", "name": "Bank of England Policy Rate", "country": "GB",
     "frequency": "M", "unit": "percent", "category": "policy_rate", "source": "FRED"},
    {"series_id": "IRSTCB01JPM156N", "name": "Bank of Japan Policy Rate", "country": "JP",
     "frequency": "M", "unit": "percent", "category": "policy_rate", "source": "FRED"},
]


class FREDProvider:
    name = "fred"
    display_name = "FRED — Federal Reserve Economic Data"
    requires_api_key = True

    def __init__(self) -> None:
        self._settings = get_settings()
        self.api_key = self._settings.fred_api_key
        self.last_error: str | None = None

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def list_series(self) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for meta in SERIES_REGISTRY:
            if self.enabled:
                status = DataStatus.HISTORICAL.value
                note = None
                requires_key = True
            else:
                status = DataStatus.UNAVAILABLE.value
                note = "FRED_API_KEY not configured"
                requires_key = True
            rows.append({
                **meta,
                "status": status,
                "requires_api_key": requires_key,
                "last_observation_date": None,
                "last_release_date": None,
                "note": note,
            })
        return rows

    def get_observations(self, series_id: str, limit: int = 100) -> dict[str, Any]:
        if not self.enabled:
            return {
                "series_id": series_id,
                "observations": [],
                "status": DataStatus.UNAVAILABLE.value,
                "note": "FRED_API_KEY not configured",
            }
        try:
            with httpx.Client(timeout=self._settings.http_timeout) as client:
                resp = client.get(
                    f"{BASE_URL}/series/observations",
                    params={"series_id": series_id, "api_key": self.api_key,
                            "file_type": "json", "sort_order": "desc", "limit": str(limit)},
                )
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:  # network / HTTP / parse failure
            self.last_error = f"{type(exc).__name__}: {exc}"
            logger.warning("fred observations failed: %s", self.last_error)
            return {"series_id": series_id, "observations": [],
                    "status": DataStatus.UNAVAILABLE.value, "note": self.last_error}

        observations: list[dict[str, Any]] = []
        for row in reversed(data.get("observations", [])):
            value = row.get("value")
            if value in (None, ".", ""):
                continue
            observations.append({
                "date": row.get("date"),
                "value": float(value),
                "release_date": row.get("release_date"),
                "is_revised": bool(row.get("is_revised", False)),
            })
        return {"series_id": series_id, "observations": observations,
                "status": DataStatus.HISTORICAL.value, "note": None}

    def health_check(self) -> bool:
        if not self.enabled:
            return False
        try:
            with httpx.Client(timeout=self._settings.http_timeout) as client:
                resp = client.get(f"{BASE_URL}/series", params={"series_id": "CPIAUCSL",
                                "api_key": self.api_key, "file_type": "json"})
            return resp.status_code == 200
        except Exception:
            return False
