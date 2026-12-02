"""Closed data-status vocabulary, severity ordering and domain constants.

Statuses (frozen by API_SPEC §1 / ADR-0003):
    LIVE | DELAYED | EOD | REFERENCE | HISTORICAL | SIMULATED | UNAVAILABLE
"""

from __future__ import annotations

from enum import Enum


class DataStatus(str, Enum):
    LIVE = "LIVE"
    DELAYED = "DELAYED"
    EOD = "EOD"
    REFERENCE = "REFERENCE"
    HISTORICAL = "HISTORICAL"
    SIMULATED = "SIMULATED"
    UNAVAILABLE = "UNAVAILABLE"


# Higher = fresher / more trustworthy. Real-data states outrank SIMULATED;
# UNAVAILABLE is the weakest.
_STATUS_SEVERITY: dict[DataStatus, int] = {
    DataStatus.LIVE: 7,
    DataStatus.DELAYED: 6,
    DataStatus.EOD: 5,
    DataStatus.REFERENCE: 4,
    DataStatus.HISTORICAL: 3,
    DataStatus.SIMULATED: 2,
    DataStatus.UNAVAILABLE: 0,
}

# Aggregated / derived series inherit the *weakest* input status.
def weakest_status(statuses: list[DataStatus]) -> DataStatus:
    if not statuses:
        return DataStatus.UNAVAILABLE
    return min(statuses, key=lambda s: _STATUS_SEVERITY.get(s, 0))


def strongest_status(statuses: list[DataStatus]) -> DataStatus:
    if not statuses:
        return DataStatus.UNAVAILABLE
    return max(statuses, key=lambda s: _STATUS_SEVERITY.get(s, 0))


def most_frequent_status(statuses: list[DataStatus]) -> DataStatus:
    """Most frequent status for list/matrix payloads (API_SPEC §1)."""
    if not statuses:
        return DataStatus.UNAVAILABLE
    counts: dict[DataStatus, int] = {}
    for s in statuses:
        counts[s] = counts.get(s, 0) + 1
    return max(counts, key=lambda s: (counts[s], _STATUS_SEVERITY.get(s, 0)))


ALL_TIMEFRAMES: list[str] = [
    "1m", "5m", "15m", "30m", "1h", "4h", "1D", "1W",
]

CURRENCIES: list[str] = ["USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"]

FOREX_PAIRS: list[str] = [
    "EURUSD", "EURGBP", "EURJPY", "EURCHF", "EURCAD", "EURAUD", "EURNZD",
    "GBPUSD", "GBPJPY", "GBPCHF", "GBPCAD", "GBPAUD", "GBPNZD",
    "AUDUSD", "AUDJPY", "AUDCHF", "AUDCAD", "AUDNZD",
    "NZDUSD", "NZDJPY", "NZDCHF", "NZDCAD",
    "USDJPY", "USDCHF", "USDCAD",
    "CADJPY", "CADCHF", "CHFJPY",
]

CROSS_ASSET: list[str] = ["DXY", "XAUUSD"]

RESERVED_SYMBOLS: list[str] = ["US10Y", "US02Y", "SPX", "NASDAQ", "WTI", "BTCUSD"]

ALL_SYMBOLS: list[str] = FOREX_PAIRS + CROSS_ASSET + RESERVED_SYMBOLS


def split_pair(symbol: str) -> tuple[str, str] | None:
    """Split a canonical pair symbol into (base, quote). Returns None for crosses."""
    for ccy in CURRENCIES:
        if symbol.startswith(ccy) and symbol[len(ccy):] in CURRENCIES:
            return ccy, symbol[len(ccy):]
    return None
