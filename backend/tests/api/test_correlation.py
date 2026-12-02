"""Correlation tests."""


async def test_correlation_shape(client):
    r = await client.get("/api/v1/correlation",
                         params={"symbols": "EURUSD,GBPUSD,USDJPY"})
    assert r.status_code == 200
    data = r.json()["data"]
    n = len(data["symbols"])
    assert len(data["matrix"]) == n
    for row in data["matrix"]:
        assert len(row) == n


async def test_correlation_diag_and_symmetry(client):
    r = await client.get("/api/v1/correlation",
                         params={"symbols": "EURUSD,GBPUSD,USDJPY,EURJPY"})
    m = r.json()["data"]["matrix"]
    n = len(m)
    for i in range(n):
        assert abs(m[i][i] - 1.0) < 1e-9
        for j in range(n):
            assert abs(m[i][j] - m[j][i]) < 1e-9


async def test_correlation_bad_method(client):
    r = await client.get("/api/v1/correlation",
                         params={"symbols": "EURUSD,GBPUSD", "method": "kendall"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "VALIDATION_ERROR"
