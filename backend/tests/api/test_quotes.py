"""Quote endpoint tests."""


async def test_quote_demo_simulated(client):
    r = await client.get("/api/v1/market/quote", params={"symbol": "EURUSD"})
    assert r.status_code == 200
    q = r.json()["data"]
    assert q["is_simulated"] is True
    assert q["status"] == "SIMULATED"
    assert q["price"] is not None
    assert q["price"] == q["mid"]


async def test_quote_unknown_symbol(client):
    r = await client.get("/api/v1/market/quote", params={"symbol": "NOTAPAIR"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_SYMBOL"


async def test_quotes_batch(client):
    r = await client.get("/api/v1/market/quotes", params={"symbols": "EURUSD,GBPUSD"})
    assert r.status_code == 200
    data = r.json()["data"]
    assert len(data) == 2


async def test_quote_deterministic(client):
    r1 = await client.get("/api/v1/market/quote", params={"symbol": "EURUSD"})
    r2 = await client.get("/api/v1/market/quote", params={"symbol": "EURUSD"})
    assert r1.json()["data"]["price"] == r2.json()["data"]["price"]


async def test_quotes_reserved_unavailable(client):
    r = await client.get("/api/v1/market/quotes", params={"symbols": "EURUSD,US10Y"})
    data = r.json()["data"]
    assert all(q["symbol"] != "US10Y" for q in data)
    assert r.json()["meta"]["warnings"]
