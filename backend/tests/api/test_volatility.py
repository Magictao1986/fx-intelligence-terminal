"""Volatility tests."""


async def test_volatility_rows(client):
    r = await client.get("/api/v1/volatility")
    assert r.status_code == 200
    rows = r.json()["data"]
    assert rows
    row = rows[0]
    for k in ("symbol", "atr", "atr_pct", "hv_annualized", "rank", "window", "sample_size"):
        assert k in row
