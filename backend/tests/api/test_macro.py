"""Macro series / observations tests (no FRED key -> UNAVAILABLE)."""


async def test_macro_series_unavailable(client):
    r = await client.get("/api/v1/macro/series")
    assert r.status_code == 200
    rows = r.json()["data"]
    assert rows
    assert all(row["status"] == "UNAVAILABLE" for row in rows)
    assert all(row["requires_api_key"] is True for row in rows)
    assert all(row["note"] for row in rows)


async def test_macro_series_catalog_complete(client):
    r = await client.get("/api/v1/macro/series")
    rows = r.json()["data"]
    assert len(rows) >= 10
    ids = {row["series_id"] for row in rows}
    # CPI, PCE, nonfarm payrolls, unemployment, federal funds, yields, GDP,
    # ECB policy rate must all be present in the directory.
    for required in ("CPIAUCSL", "PCEPI", "PAYEMS", "UNRATE", "FEDFUNDS",
                     "DFF", "GDP", "DGS10", "DGS2", "ECBDFR"):
        assert required in ids


async def test_macro_observations_empty(client):
    r = await client.get("/api/v1/macro/observations", params={"series_id": "CPIAUCSL"})
    assert r.status_code == 200
    data = r.json()["data"]
    assert data["observations"] == []
    assert r.json()["meta"]["status"] == "UNAVAILABLE"


async def test_macro_unknown_series(client):
    r = await client.get("/api/v1/macro/observations", params={"series_id": "NOPE"})
    assert r.status_code == 404
