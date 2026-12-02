"""Demo/live mode isolation tests."""


async def test_demo_all_simulated(client):
    r = await client.get("/api/v1/market/quotes",
                         params={"symbols": "EURUSD,GBPUSD,USDJPY"})
    for q in r.json()["data"]:
        assert q["is_simulated"] is True
        assert q["status"] == "SIMULATED"


async def test_live_no_demo(live_client):
    r = await live_client.get("/api/v1/providers/status")
    names = [p["name"] for p in r.json()["data"]]
    assert "demo" not in names
    assert "frankfurter" in names


async def test_live_dxy_unavailable(live_client):
    r = await live_client.get("/api/v1/market/quote", params={"symbol": "DXY"})
    q = r.json()["data"]
    assert q["status"] == "UNAVAILABLE"
    assert q["price"] is None
