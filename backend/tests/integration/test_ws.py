"""WebSocket integration tests (sync TestClient, offline)."""

from fastapi.testclient import TestClient


def test_ws_market_snapshot(demo_env):
    from app.main import create_app
    app = create_app()
    with TestClient(app) as client:
        with client.websocket_connect("/ws/market") as ws:
            ws.send_json({"action": "subscribe", "symbols": ["EURUSD"]})
            msg = ws.receive_json()
            assert msg["type"] == "quote"
            assert msg["data"]["symbol"] == "EURUSD"


def test_ws_ping_pong(demo_env):
    from app.main import create_app
    app = create_app()
    with TestClient(app) as client:
        with client.websocket_connect("/ws/market") as ws:
            ws.send_json({"action": "ping"})
            msg = ws.receive_json()
            assert msg["type"] == "pong"


def test_ws_dashboard_push(demo_env):
    from app.main import create_app
    from app.services import state
    app = create_app()
    state.get_settings().dashboard_push_interval = 1
    with TestClient(app) as client:
        with client.websocket_connect("/ws/dashboard") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "dashboard"
            assert "quotes" in msg["data"]
            assert "strength" in msg["data"]
            assert "providers" in msg["data"]
