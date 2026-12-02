"""Provider status endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.envelope import control_success
from app.services.state import get_manager

router = APIRouter(prefix="/api/v1", tags=["providers"])


@router.get("/providers/status")
def provider_status():
    rows = get_manager().providers_status()
    # Control-plane payload: our own delivery is LIVE; each row still carries
    # its individual data_status / last_error for the actual feed.
    return control_success(rows, provider="system")
