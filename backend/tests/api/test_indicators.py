"""Technical indicator tests."""


async def test_indicators_basic(client):
    r = await client.get("/api/v1/indicators",
                         params={"symbol": "EURUSD", "timeframe": "1D",
                                 "indicators": "ema20,rsi,macd"})
    assert r.status_code == 200
    series = r.json()["data"]["series"]
    assert "ema20" in series
    assert "rsi14" in series
    assert "macd" in series


async def test_indicators_unknown(client):
    r = await client.get("/api/v1/indicators",
                         params={"symbol": "EURUSD", "indicators": "bogus"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_indicators_provenance(client):
    r = await client.get("/api/v1/indicators",
                         params={"symbol": "EURUSD", "indicators": "rsi"})
    prov = r.json()["data"]["provenance"]
    assert prov["provider"]
