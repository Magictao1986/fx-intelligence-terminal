"""CFTC Commitments of Traders provider (public bulk feed).

Source of truth: CFTC's own current-week futures-only CSV
(``/dea/newcot/deafut.txt``). ``cftc.gov`` rejects non-browser user agents with
403 and the old ``/dea/futures/deafut.txt`` path was retired, so both the path
and the request headers matter.

If the feed is unreachable or cannot be parsed, the report is ``UNAVAILABLE``
with an empty item list — positions are never fabricated.
"""

from __future__ import annotations

import csv
import io
import logging
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.enums import DataStatus
from app.core.envelope import utc_now_iso

logger = logging.getLogger("fx_terminal.providers.cftc")

REPORT_URL = "https://www.cftc.gov/dea/newcot/deafut.txt"
# cftc.gov sits behind a WAF that 403s default HTTP-library agents.
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)
# Contract name prefix -> ISO currency code (legacy futures-only report).
CONTRACT_MAP: dict[str, str] = {
    "EURO FX": "EUR",
    "BRITISH POUND": "GBP",
    "JAPANESE YEN": "JPY",
    "SWISS FRANC": "CHF",
    "CANADIAN DOLLAR": "CAD",
    "AUSTRALIAN DOLLAR": "AUD",
    "NEW ZEALAND DOLLAR": "NZD",
}

# Fixed column positions in the legacy futures-only CSV.
COL_NAME = 0
COL_REPORT_DATE = 2
COL_OI = 7
COL_NC_LONG = 8
COL_NC_SHORT = 9
COL_NC_SPREAD = 10
COL_C_LONG = 11
COL_C_SHORT = 12
COL_NR_LONG = 15
COL_NR_SHORT = 16


class CftcProvider:
    name = "cftc"
    display_name = "CFTC Commitments of Traders"
    requires_api_key = False

    def __init__(self) -> None:
        self._settings = get_settings()
        self.last_error: str | None = None
        # A blocked/unreachable public feed must not be retried on every poll.
        self._retry_after = 0.0

    def _in_backoff(self) -> bool:
        return time.monotonic() < self._retry_after

    def _fetch(self) -> str:
        headers = {
            "User-Agent": USER_AGENT,
            "Accept": "text/plain,text/csv,*/*",
            "Accept-Language": "en-US,en;q=0.9",
        }
        with httpx.Client(timeout=self._settings.http_timeout, headers=headers,
                          follow_redirects=True) as client:
            resp = client.get(REPORT_URL)
        resp.raise_for_status()
        return resp.text

    def health_check(self) -> bool:
        if self._in_backoff():
            return False
        try:
            text = self._fetch()
            return bool(text.strip())
        except Exception as exc:
            self.last_error = f"{type(exc).__name__} while fetching CFTC report"
            self._retry_after = time.monotonic() + 900.0
            logger.warning("cftc health check failed: %s", self.last_error)
            return False

    def get_report(self) -> dict[str, Any]:
        if self._in_backoff():
            return {
                "report_date": None, "release_date": None, "source": "CFTC",
                "status": DataStatus.UNAVAILABLE.value, "items": [],
                "note": f"CFTC feed unreachable (retry suppressed): {self.last_error}",
            }
        try:
            text = self._fetch()
        except Exception as exc:
            self.last_error = f"{type(exc).__name__} while fetching CFTC report"
            self._retry_after = time.monotonic() + 900.0
            logger.warning("cftc report unavailable: %s", self.last_error)
            return {
                "report_date": None, "release_date": None, "source": "CFTC",
                "status": DataStatus.UNAVAILABLE.value, "items": [],
                "note": f"CFTC feed unreachable: {self.last_error}",
            }

        items = self._parse(text)
        if not items:
            self.last_error = "CFTC feed reachable but no supported currency rows were parsed"
            logger.warning("cftc: %s", self.last_error)
            return {
                "report_date": None, "release_date": None, "source": "CFTC",
                "status": DataStatus.UNAVAILABLE.value, "items": [],
                "note": self.last_error,
            }

        report_date = items[0].get("report_date")
        return {
            "report_date": report_date,
            "release_date": _scheduled_release(report_date),
            "source": "CFTC legacy futures-only report",
            "status": DataStatus.HISTORICAL.value,
            "items": items,
            "note": "Weekly report; positions as of Tuesday, published the following Friday.",
        }

    @staticmethod
    def _parse(text: str) -> list[dict[str, Any]]:
        """Parse fixed-column rows; keep the highest-OI contract per currency."""
        best: dict[str, dict[str, Any]] = {}
        report_date: str | None = None
        for row in csv.reader(io.StringIO(text)):
            if len(row) <= COL_NR_SHORT:
                continue
            name = row[COL_NAME].strip().upper()
            currency = next((code for prefix, code in CONTRACT_MAP.items()
                             if name.startswith(prefix)), None)
            if currency is None:
                continue
            try:
                oi = int(row[COL_OI])
                item = {
                    "currency": currency,
                    "contract": row[COL_NAME].strip(),
                    "report_date": row[COL_REPORT_DATE].strip(),
                    "open_interest": oi,
                    "commercial_long": int(row[COL_C_LONG]),
                    "commercial_short": int(row[COL_C_SHORT]),
                    "commercial_net": int(row[COL_C_LONG]) - int(row[COL_C_SHORT]),
                    "noncommercial_long": int(row[COL_NC_LONG]),
                    "noncommercial_short": int(row[COL_NC_SHORT]),
                    "noncommercial_net": int(row[COL_NC_LONG]) - int(row[COL_NC_SHORT]),
                    "noncommercial_spread": int(row[COL_NC_SPREAD]),
                    "nonreportable_long": int(row[COL_NR_LONG]),
                    "nonreportable_short": int(row[COL_NR_SHORT]),
                    "net_change_wow": None,
                    "net_percentile": None,
                }
            except (TypeError, ValueError):
                continue
            prev = best.get(currency)
            if prev is None or item["open_interest"] > prev["open_interest"]:
                best[currency] = item
                report_date = item["report_date"]

        order = ["EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"]
        return [best[c] for c in order if c in best]


def _scheduled_release(report_date: str | None) -> str | None:
    """CFTC publishes Tuesday's positions on Friday (14:30 CT)."""
    if not report_date:
        return None
    try:
        d = date.fromisoformat(report_date)
    except ValueError:
        return None
    return (d + timedelta(days=3)).isoformat()
