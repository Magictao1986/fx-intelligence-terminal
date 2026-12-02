"""Health endpoint tests."""


async def test_health_ok(client):
    r = await client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["data"]["status"] == "ok"
    assert body["data"]["mode"] == "demo"
    assert body["data"]["database"] == "ok"
    assert isinstance(body["data"]["providers"], list)


async def test_health_meta(client):
    r = await client.get("/api/v1/health")
    meta = r.json()["meta"]
    assert meta["generated_at"]
    assert "status" in meta


async def test_health_control_plane_live(client):
    """Health is locally generated: meta.status must be LIVE, never UNAVAILABLE."""
    r = await client.get("/api/v1/health")
    meta = r.json()["meta"]
    assert meta["status"] == "LIVE"
    assert meta["provider"] == "system"
