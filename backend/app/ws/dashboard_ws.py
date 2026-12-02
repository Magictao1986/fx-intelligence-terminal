"""/ws/dashboard — periodic quotes + strength + providers snapshot."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.envelope import utc_now_iso
from app.db.session import get_session_factory
from app.services.analysis_service import AnalysisService
from app.services.quote_service import QuoteService
from app.services.state import get_manager, get_settings

logger = logging.getLogger("fx_terminal.ws.dashboard")
router = APIRouter()


def _build_dashboard() -> dict:
    manager = get_manager()
    session = get_session_factory()()
    quotes_payload: list[dict] = []
    strength: dict = {}
    try:
        qs = QuoteService(session)
        quotes, _warnings = qs.get_quotes(qs.default_symbols())
        quotes_payload = [q.to_dict() for q in quotes]
        try:
            strength = AnalysisService(session).currency_strength("1D")
        except Exception as exc:
            logger.warning("dashboard strength failed: %s", exc)
            strength = {}
    finally:
        session.close()

    try:
        providers = manager.providers_status()
    except Exception as exc:
        logger.warning("dashboard providers failed: %s", exc)
        providers = []

    return {
        "quotes": quotes_payload,
        "strength": strength,
        "providers": providers,
        "generated_at": utc_now_iso(),
    }


@router.websocket("/ws/dashboard")
async def dashboard_websocket(ws: WebSocket) -> None:
    await ws.accept()
    settings = get_settings()
    stop = asyncio.Event()

    async def push_loop() -> None:
        while not stop.is_set():
            await asyncio.sleep(settings.dashboard_push_interval)
            try:
                payload = await asyncio.to_thread(_build_dashboard)
                await ws.send_json({
                    "type": "dashboard",
                    "data": payload,
                    "meta": {"status": "SIMULATED" if settings.is_demo else "REFERENCE",
                             "provider": "mixed", "generated_at": utc_now_iso()},
                })
            except Exception as exc:
                logger.warning("dashboard push failed: %s", exc)
                return

    push_task = asyncio.create_task(push_loop())
    try:
        while True:
            await ws.receive_json()
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.info("dashboard websocket closed: %s", exc)
    finally:
        stop.set()
        push_task.cancel()
