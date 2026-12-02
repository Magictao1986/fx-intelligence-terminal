"""Candles endpoint tests."""

REQUIRED_PROVENANCE = {
    "provider", "source_timestamp", "received_timestamp", "timeframe", "price_type",
    "status", "is_simulated", "is_aggregated", "ohlc_construction", "license",
}


async def test_candles_demo(client):
    r = await client.get("/api/v1/market/candles",
                         params={"symbol": "EURUSD", "timeframe": "1D", "limit": 200})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["count"] == 200
    assert REQUIRED_PROVENANCE <= set(data["provenance"].keys())


async def test_candles_limit_max(client):
    r = await client.get("/api/v1/market/candles",
                         params={"symbol": "EURUSD", "timeframe": "1D", "limit": 2000})
    assert r.status_code == 200
    assert r.json()["data"]["count"] <= 2000


async def test_candles_unknown_symbol(client):
    r = await client.get("/api/v1/market/candles",
                         params={"symbol": "NOPE", "timeframe": "1D"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_SYMBOL"


async def test_candles_unsupported_live(live_client):
    r = await live_client.get("/api/v1/market/candles",
                             params={"symbol": "EURUSD", "timeframe": "1h"})
    assert r.status_code == 400
    err = r.json()["error"]
    assert err["code"] == "UNSUPPORTED_TIMEFRAME"
    assert err["detail"]["supported"] == ["1D", "1W"]


async def test_candles_volume_null(client):
    r = await client.get("/api/v1/market/candles",
                         params={"symbol": "EURUSD", "timeframe": "1D", "limit": 10})
    candles = r.json()["data"]["candles"]
    assert all(c["v"] is None for c in candles)
