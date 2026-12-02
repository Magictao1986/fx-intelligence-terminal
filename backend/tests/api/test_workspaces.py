"""Workspace CRUD + persistence tests."""


async def test_default_workspaces(client):
    r = await client.get("/api/v1/workspaces")
    assert r.status_code == 200
    assert len(r.json()["data"]) == 2


async def test_workspaces_control_plane_live(client):
    r = await client.get("/api/v1/workspaces")
    assert r.json()["meta"]["status"] == "LIVE"
    assert r.json()["meta"]["provider"] == "local"
    r2 = await client.post("/api/v1/workspaces", json={"name": "Ctrl"})
    assert r2.json()["meta"]["status"] == "LIVE"


async def test_create_persist(client):
    r = await client.post("/api/v1/workspaces",
                          json={"name": "Mine", "layout_mode": "modern", "layout_json": {"widgets": []}})
    assert r.status_code == 201
    ws_id = r.json()["data"]["id"]
    r2 = await client.get("/api/v1/workspaces")
    assert any(w["id"] == ws_id for w in r2.json()["data"])


async def test_update_404(client):
    r = await client.put("/api/v1/workspaces/ws_nope", json={"name": "X"})
    assert r.status_code == 404


async def test_update_workspace(client):
    created = (await client.post("/api/v1/workspaces", json={"name": "Old"})).json()["data"]
    r = await client.put(f"/api/v1/workspaces/{created['id']}", json={"name": "New"})
    assert r.status_code == 200
    assert r.json()["data"]["name"] == "New"


async def test_delete_workspace(client):
    created = (await client.post("/api/v1/workspaces", json={"name": "Tmp"})).json()["data"]
    r = await client.delete(f"/api/v1/workspaces/{created['id']}")
    assert r.status_code == 200
    r2 = await client.delete(f"/api/v1/workspaces/{created['id']}")
    assert r2.status_code == 404
