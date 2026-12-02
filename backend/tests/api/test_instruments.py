"""Instruments and symbol list tests."""


async def test_instruments_count(client):
    r = await client.get("/api/v1/market/instruments")
    data = r.json()["data"]
    symbols = {x["symbol"] for x in data}
    assert len(symbols) == 36  # 28 forex + DXY + XAUUSD + 6 reserved
    assert {"EURUSD", "DXY", "XAUUSD", "US10Y"} <= symbols


async def test_symbols_enabled_only(client):
    r = await client.get("/api/v1/market/symbols")
    syms = r.json()["data"]
    assert "EURUSD" in syms
    assert "US10Y" not in syms


async def test_capability_matrix(client):
    r = await client.get("/api/v1/market/instruments")
    caps = r.json()["meta"]["capabilities"]
    assert "EURUSD" in caps
    assert caps["EURUSD"]["timeframes"]
