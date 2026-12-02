"""Error envelope tests."""


async def test_error_envelope(client):
    r = await client.get("/api/v1/market/quote", params={"symbol": "NOPE"})
    err = r.json()["error"]
    assert set(err.keys()) >= {"code", "message", "detail"}


async def test_validation_error_envelope(client):
    r = await client.get("/api/v1/market/candles",
                         params={"symbol": "EURUSD", "timeframe": "1D", "limit": 99999})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
