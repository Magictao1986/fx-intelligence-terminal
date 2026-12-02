"""/ws/market — per-connection subscriptions, snapshot on subscribe, timed pushes."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.envelope import utc_now_iso
from app.services.state import get_manager, get_settings

logger = logging.getLogger("fx_terminal.ws.market")
router = APIRouter()


@router.websocket("/ws/market")
async def market_websocket(ws: WebSocket) -> None:
    await ws.accept()
    manager = get_manager()
    settings = get_settings()
    subscriptions: set[str] = set()
    stop = asyncio.Event()

    async def push_loop() -> None:
        while not stop.is_set():
            await asyncio.sleep(settings.ws_push_interval)
            for symbol in list(subscriptions):
                try:
                    quote = manager.get_quote(symbol)
                    if quote is None:
                        continue
                    await ws.send_json({
                        "type": "quote",
                        "data": quote.to_dict(),
                        "meta": {
                            "status": quote.status.value,
                            "provider": quote.provider,
                            "generated_at": utc_now_iso(),
                        },
                    })
                except Exception as exc:  # isolate this connection
                    logger.warning("market push failed for %s: %s", symbol, exc)
                    return

    push_task = asyncio.create_task(push_loop())
    try:
        while True:
            msg = await ws.receive_json()
            action = msg.get("action")
            symbols = msg.get("symbols", []) or []

            if action == "subscribe":
                for symbol in symbols:
                    subscriptions.add(symbol)
                # Immediate snapshot per subscribed symbol.
                for symbol in symbols:
                    quote = manager.get_quote(symbol)
                    if quote is None:
                        continue
                    await ws.send_json({
                        "type": "quote",
                        "data": quote.to_dict(),
                        "meta": {
                            "status": quote.status.value,
                            "provider": quote.provider,
                            "generated_at": utc_now_iso(),
                        },
                    })
            elif action == "unsubscribe":
                for symbol in symbols:
                    subscriptions.discard(symbol)
            elif action == "ping":
                await ws.send_json({"type": "pong", "data": {"time_utc": utc_now_iso()}})
    except WebSocketDisconnect:
        pass
    except Exception as exc:  # malformed frame / transport drop
        logger.info("market websocket closed: %s", exc)
    finally:
        stop.set()
        push_task.cancel()
        subscriptions.clear()
