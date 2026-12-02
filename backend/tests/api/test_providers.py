"""Provider status tests."""


async def test_providers_status_fields(client):
    r = await client.get("/api/v1/providers/status")
    assert r.status_code == 200
    rows = r.json()["data"]
    assert rows
    for row in rows:
        for key in ("name", "display_name", "enabled", "healthy", "data_status",
                    "requires_api_key", "capabilities", "last_error"):
            assert key in row


async def test_providers_control_plane_live(client):
    r = await client.get("/api/v1/providers/status")
    meta = r.json()["meta"]
    assert meta["status"] == "LIVE"


async def test_cftc_unavailable_with_last_error(client):
    r = await client.get("/api/v1/providers/status")
    row = next(p for p in r.json()["data"] if p["name"] == "cftc")
    assert row["data_status"] == "UNAVAILABLE"
    assert row["healthy"] is False
    assert row["last_error"]


async def test_demo_capabilities(client):
    r = await client.get("/api/v1/providers/status")
    demo = next(p for p in r.json()["data"] if p["name"] == "demo")
    assert demo["capabilities"]["timeframes"] == [
        "1m", "5m", "15m", "30m", "1h", "4h", "1D", "1W"]
    assert demo["data_status"] == "SIMULATED"
