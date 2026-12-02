"""COT report tests."""


async def test_cot_unavailable(client):
    r = await client.get("/api/v1/cot")
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["status"] == "UNAVAILABLE"
    assert isinstance(data["items"], list)
