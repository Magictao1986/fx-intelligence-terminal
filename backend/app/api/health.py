"""Health endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.envelope import control_success, utc_now_iso
from app.services.state import get_manager
from app.api.deps import get_session

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health")
def health(session: Session = Depends(get_session)):
    settings = get_settings()
    database = "ok"
    try:
        session.execute(text("SELECT 1"))
    except Exception:
        database = "error"

    providers = [
        {"name": p["name"], "healthy": p["healthy"]}
        for p in get_manager().providers_status()
    ]
    data = {
        "status": "ok" if database == "ok" else "degraded",
        "version": settings.app_version,
        "mode": settings.data_mode,
        "time_utc": utc_now_iso(),
        "database": database,
        "providers": providers,
    }
    return control_success(data, provider="system")
