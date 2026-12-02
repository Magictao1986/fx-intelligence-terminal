"""Currency strength tests."""


async def test_strength_eight_currencies(client):
    r = await client.get("/api/v1/currency-strength")
    assert r.status_code == 200
    data = r.json()["data"]
    assert len(data["currencies"]) == 8


async def test_strength_constraint_sum(client):
    r = await client.get("/api/v1/currency-strength")
    data = r.json()["data"]
    assert abs(data["constraint_sum"]) < 1e-9


async def test_strength_rows_fields(client):
    r = await client.get("/api/v1/currency-strength")
    row = r.json()["data"]["currencies"][0]
    for k in ("currency", "strength", "rank", "change", "confidence", "sample_size", "quality"):
        assert k in row
