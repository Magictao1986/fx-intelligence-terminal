"""Watchlist CRUD tests."""


async def test_default_watchlist(client):
    r = await client.get("/api/v1/watchlist")
    items = r.json()["data"]["items"]
    assert any(i["symbol"] == "EURUSD" for i in items)


async def test_add_duplicate_conflict(client):
    r = await client.post("/api/v1/watchlist", json={"symbol": "NZDUSD"})
    assert r.status_code == 201
    r2 = await client.post("/api/v1/watchlist", json={"symbol": "NZDUSD"})
    assert r2.status_code == 409
    assert r2.json()["error"]["code"] == "CONFLICT"


async def test_add_unknown(client):
    r = await client.post("/api/v1/watchlist", json={"symbol": "NOPE"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "INVALID_SYMBOL"


async def test_delete_and_404(client):
    await client.post("/api/v1/watchlist", json={"symbol": "AUDUSD"})
    r = await client.delete("/api/v1/watchlist", params={"symbol": "AUDUSD"})
    assert r.status_code == 200
    r2 = await client.delete("/api/v1/watchlist", params={"symbol": "AUDUSD"})
    assert r2.status_code == 404


async def test_watchlist_control_plane_live(client):
    r = await client.get("/api/v1/watchlist")
    assert r.json()["meta"]["status"] == "LIVE"
    assert r.json()["meta"]["provider"] == "local"
    r2 = await client.post("/api/v1/watchlist", json={"symbol": "NZDUSD"})
    assert r2.json()["meta"]["status"] == "LIVE"


async def test_reorder(client):
    symbols = [i["symbol"] for i in
               (await client.get("/api/v1/watchlist")).json()["data"]["items"]]
    rev = list(reversed(symbols))
    r = await client.put("/api/v1/watchlist/order", json={"symbols": rev})
    assert r.status_code == 200
    assert [i["symbol"] for i in r.json()["data"]["items"]] == rev


async def test_partial_reorder_is_strict_and_contiguous(client):
    r = await client.put("/api/v1/watchlist/order", json={"symbols": ["XAUUSD", "GBPJPY"]})
    assert r.status_code == 200
    items = r.json()["data"]["items"]
    assert [i["symbol"] for i in items[:2]] == ["XAUUSD", "GBPJPY"]
    assert [i["sort_order"] for i in items] == list(range(len(items)))
