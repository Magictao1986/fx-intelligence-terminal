"""Standard REST response envelope (API_SPEC §1)."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.core.enums import DataStatus, most_frequent_status


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def utc_now_iso() -> str:
    """ISO-8601 UTC string with a trailing `Z`."""
    dt = utc_now().replace(microsecond=0)
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def success(
    data: Any,
    *,
    provider: str = "mixed",
    status: DataStatus | str | None = None,
    warnings: list[str] | None = None,
    status_counts: dict[str, int] | None = None,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Wrap a 2xx payload in `{data, meta}`."""
    if isinstance(status, DataStatus):
        status_value = status.value
    else:
        status_value = status if status is not None else DataStatus.UNAVAILABLE.value

    meta: dict[str, Any] = {
        "status": status_value,
        "provider": provider,
        "generated_at": utc_now_iso(),
        "warnings": warnings or [],
    }
    if status_counts:
        meta["status_counts"] = status_counts
    if extra_meta:
        meta.update(extra_meta)

    return {"data": data, "meta": meta}


def control_success(
    data: Any,
    *,
    provider: str = "system",
    warnings: list[str] | None = None,
    extra_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Wrap a control-plane payload (health / providers / watchlist / workspaces).

    Per API_SPEC §1, locally generated data reports `meta.status = "LIVE"`;
    UNAVAILABLE is reserved for missing market data, never for our own delivery.
    """
    return success(
        data,
        provider=provider,
        status=DataStatus.LIVE.value,
        warnings=warnings,
        extra_meta=extra_meta,
    )


def status_from_items(items: list[dict[str, Any]]) -> tuple[DataStatus, dict[str, int]]:
    """Most-frequent item status + distribution map for list payloads."""
    statuses: list[DataStatus] = []
    counts: dict[str, int] = {}
    for item in items:
        raw = item.get("status")
        try:
            st = DataStatus(raw)
        except ValueError:
            st = DataStatus.UNAVAILABLE
        statuses.append(st)
        counts[st.value] = counts.get(st.value, 0) + 1
    return most_frequent_status(statuses), counts
