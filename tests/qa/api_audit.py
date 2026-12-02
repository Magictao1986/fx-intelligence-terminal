#!/usr/bin/env python3
"""Standalone black-box audit for the FX Intelligence Terminal REST API.

Does NOT import any backend module. Talks to a running instance over HTTP and
verifies envelope shape, data-honesty rules, mode isolation and error codes
against docs/API_SPEC.md / docs/ADR/0003.

Usage:
    python tests/qa/api_audit.py --base http://127.0.0.1:8030 --mode demo
    python tests/qa/api_audit.py --base http://127.0.0.1:8031 --mode live

Exit code 0 = all checks PASS; 1 = at least one FAIL/PARTIAL.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

FX_28 = {
    "EURUSD", "EURGBP", "EURJPY", "EURCHF", "EURCAD", "EURAUD", "EURNZD",
    "GBPUSD", "GBPJPY", "GBPCHF", "GBPCAD", "GBPAUD", "GBPNZD",
    "AUDUSD", "AUDJPY", "AUDCHF", "AUDCAD", "AUDNZD",
    "NZDUSD", "NZDJPY", "NZDCHF", "NZDCAD",
    "USDJPY", "USDCHF", "USDCAD", "CADJPY", "CADCHF", "CHFJPY",
}

PROV_FIELDS = {
    "symbol", "provider", "timeframe", "price_type", "status", "is_simulated",
    "is_aggregated", "aggregated_from", "source_timestamp", "received_timestamp",
    "ohlc_construction", "license", "note",
}


class Audit:
    def __init__(self, base: str, mode: str) -> None:
        self.base = base.rstrip("/")
        self.mode = mode
        self.results: list[dict] = []

    def req(self, method: str, path: str, body: dict | None = None) -> tuple[int, dict]:
        url = self.base + path
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(url, data=data, method=method)
        if data is not None:
            r.add_header("Content-Type", "application/json")
        try:
            with urllib.request.urlopen(r, timeout=40) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            payload = e.read().decode("utf-8")
            try:
                return e.code, json.loads(payload)
            except json.JSONDecodeError:
                return e.code, {"_raw": payload}

    def check(self, name: str, ok: bool, evidence: str) -> None:
        self.results.append({"name": name, "status": "PASS" if ok else "FAIL", "evidence": evidence})
        print(f"[{'PASS' if ok else 'FAIL'}] {name} — {evidence}")

    # ------------------------------------------------------------------ #
    def run(self) -> int:
        self.health()
        self.instruments()
        self.candles()
        self.strength()
        self.correlation()
        self.volatility_indicators()
        self.macro_cot()
        self.watchlist()
        self.static_pages()
        self.error_envelope()
        if self.mode == "live":
            self.live_isolation()
        else:
            self.demo_consistency()

        fails = [r for r in self.results if r["status"] != "PASS"]
        print(f"\n==== {len(self.results) - len(fails)}/{len(self.results)} PASS, "
              f"{len(fails)} FAIL (mode={self.mode}) ====")
        return 1 if fails else 0

    # ------------------------------------------------------------------ #
    def health(self) -> None:
        code, body = self.req("GET", "/api/v1/health")
        d = body.get("data", {})
        ok = (code == 200 and d.get("status") == "ok"
              and d.get("mode") == self.mode and d.get("database") == "ok")
        self.check("health: ok/mode/database", ok,
                   f"HTTP {code}, status={d.get('status')}, mode={d.get('mode')}, "
                   f"database={d.get('database')}, providers={[p['name'] for p in d.get('providers', [])]}")

    def instruments(self) -> None:
        code, body = self.req("GET", "/api/v1/market/instruments")
        rows = body.get("data", [])
        syms = {r["symbol"] for r in rows}
        fx = syms - {"DXY", "XAUUSD", "US10Y", "US02Y", "SPX", "NASDAQ", "WTI", "BTCUSD"}
        cap = body.get("meta", {}).get("capabilities", {})
        ok = (code == 200 and FX_28 <= fx and "DXY" in syms and "XAUUSD" in syms
              and isinstance(cap, dict) and len(cap) >= 30)
        self.check("instruments: 28 FX + DXY + XAUUSD + capability matrix", ok,
                   f"HTTP {code}, symbols={len(syms)} (fx={len(fx)}), capability entries={len(cap)}, "
                   f"missing_fx={sorted(FX_28 - fx)}")

    def candles(self) -> None:
        qs = urllib.parse.urlencode({"symbol": "EURUSD", "timeframe": "1D", "limit": 30})
        code, body = self.req("GET", f"/api/v1/market/candles?{qs}")
        d = body.get("data", {})
        candles = d.get("candles", [])
        prov = d.get("provenance", {})
        missing = PROV_FIELDS - set(prov)
        now = datetime.now(timezone.utc)

        def parse(t: str) -> datetime:
            dt = datetime.fromisoformat(t.replace("Z", "+00:00"))
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

        future = [c["t"] for c in candles if parse(c["t"]) > now]
        non_midnight = [c["t"] for c in candles if c["t"][11:] != "00:00:00Z" and len(c["t"]) > 10]
        vols = {c["v"] for c in candles}
        ok = (code == 200 and candles and not missing and not future
              and not non_midnight and vols <= {None})
        self.check("candles: provenance complete, 1D aligned, no future, volume null", ok,
                   f"HTTP {code}, n={len(candles)}, provenance_missing={sorted(missing)}, "
                   f"future={len(future)}, non_midnight={len(non_midnight)}, volumes={vols}, "
                   f"last={candles[-1]['t'] if candles else None}")

    def strength(self) -> None:
        code, body = self.req("GET", "/api/v1/currency-strength")
        d = body.get("data", {})
        rows = d.get("currencies", [])
        currencies = {r["currency"] for r in rows}
        cs = abs(float(d.get("constraint_sum", 1)))
        fields_ok = all({"rank", "confidence", "sample_size"} <= set(r) for r in rows)
        ok = code == 200 and len(currencies) == 8 and cs < 1e-9 and fields_ok
        self.check("strength: 8 currencies, Σ≈0, rank/confidence/sample_size", ok,
                   f"HTTP {code}, currencies={sorted(currencies)}, |constraint_sum|={cs:.2e}, "
                   f"fields_ok={fields_ok}")

    def correlation(self) -> None:
        for method in ("pearson", "spearman"):
            qs = urllib.parse.urlencode(
                {"symbols": "EURUSD,GBPUSD,USDJPY", "window": 100, "method": method})
            code, body = self.req("GET", f"/api/v1/correlation?{qs}")
            d = body.get("data", {})
            m = d.get("matrix", [])
            n = len(m)
            symmetric = all(abs(m[i][j] - m[j][i]) < 1e-9 for i in range(n) for j in range(n))
            diag = all(abs(m[i][i] - 1.0) < 1e-9 for i in range(n))
            ok = code == 200 and d.get("method") == method and symmetric and diag
            self.check(f"correlation/{method}: symmetric, diagonal=1, method honored", ok,
                       f"HTTP {code}, method={d.get('method')}, n={n}, symmetric={symmetric}, diag={diag}")

        code, body = self.req("GET", "/api/v1/correlation?symbols=EURUSD,GBPUSD&window=100&method=kendall")
        err = body.get("error", {})
        ok = code == 400 and err.get("code") in {"VALIDATION_ERROR", "UNSUPPORTED_METHOD"}
        self.check("correlation: invalid method → 400 error envelope", ok,
                   f"HTTP {code}, code={err.get('code')}, message={err.get('message')}")

    def volatility_indicators(self) -> None:
        code, body = self.req("GET", "/api/v1/volatility?timeframe=1D&window=20")
        rows = body.get("data", [])
        ok = code == 200 and len(rows) >= 20 and {"atr", "atr_pct", "hv_annualized", "rank"} <= set(rows[0])
        self.check("volatility: rows with atr/atr_pct/hv/rank", ok,
                   f"HTTP {code}, rows={len(rows)}, sample_keys={sorted(rows[0].keys()) if rows else []}")

        qs = urllib.parse.urlencode(
            {"symbol": "EURUSD", "timeframe": "1D", "indicators": "ema20,rsi,macd,atr,bb"})
        code, body = self.req("GET", f"/api/v1/indicators?{qs}")
        series = body.get("data", {}).get("series", {})
        ok = code == 200 and {"ema20", "rsi14", "macd", "atr14", "bb20"} <= set(series)
        self.check("indicators: ema20/rsi14/macd/atr14/bb20 present", ok,
                   f"HTTP {code}, series={sorted(series.keys())}")

    def macro_cot(self) -> None:
        code, body = self.req("GET", "/api/v1/macro/series")
        rows = body.get("data", [])
        ok = (code == 200 and len(rows) >= 10
              and all(r["status"] == "UNAVAILABLE" and r.get("requires_api_key") for r in rows))
        self.check("macro/series: ≥10 rows, all UNAVAILABLE + requires_api_key", ok,
                   f"HTTP {code}, rows={len(rows)}, "
                   f"statuses={ {r['status'] for r in rows} }")

        code, body = self.req("GET", "/api/v1/macro/observations?series_id=CPIAUCSL")
        obs = body.get("data", {}).get("observations", [])
        ok = code == 200 and obs == []
        self.check("macro/observations: 200 with empty observations (no fabricated data)", ok,
                   f"HTTP {code}, observations={len(obs)}, meta.status={body.get('meta', {}).get('status')}")

        code, body = self.req("GET", "/api/v1/cot")
        d = body.get("data", {})
        ok = code == 200 and d.get("status") == "UNAVAILABLE" and d.get("items") == []
        self.check("cot: UNAVAILABLE, items empty (no fabricated positions)", ok,
                   f"HTTP {code}, status={d.get('status')}, items={len(d.get('items', []))}")

    def watchlist(self) -> None:
        self.req("POST", "/api/v1/watchlist", {"symbol": "EURUSD"})
        code, body = self.req("POST", "/api/v1/watchlist", {"symbol": "EURUSD"})
        ok = code == 409 and body.get("error", {}).get("code") == "CONFLICT"
        self.check("watchlist: duplicate → 409 CONFLICT", ok,
                   f"HTTP {code}, code={body.get('error', {}).get('code')}")

        code, body = self.req("POST", "/api/v1/watchlist", {"symbol": "XYZUSD"})
        ok = code == 400 and body.get("error", {}).get("code") == "INVALID_SYMBOL"
        self.check("watchlist: unknown symbol → 400 INVALID_SYMBOL", ok,
                   f"HTTP {code}, code={body.get('error', {}).get('code')}")

    def static_pages(self) -> None:
        for path in ("/", "/charts", "/strength", "/correlation", "/volatility",
                     "/macro", "/watchlist", "/workspace", "/system"):
            try:
                with urllib.request.urlopen(self.base + path, timeout=10) as resp:
                    text = resp.read().decode("utf-8", "replace")
                    code = resp.status
                ok = code == 200 and "<html" in text.lower() and "/assets/" in text
                self.check(f"static: {path} → 200 SPA index.html", ok,
                           f"HTTP {code}, bytes={len(text)}, references_assets={'/assets/' in text}")
            except urllib.error.HTTPError as e:
                self.check(f"static: {path} → 200 SPA index.html", False, f"HTTP {e.code}")

    def error_envelope(self) -> None:
        code, body = self.req("GET", "/api/v1/market/candles?symbol=NOPE&timeframe=1D")
        err = body.get("error", {})
        ok = code == 400 and {"code", "message", "detail"} <= set(err)
        self.check("error envelope: {error:{code,message,detail}}", ok,
                   f"HTTP {code}, code={err.get('code')}, detail={err.get('detail')}")

    def live_isolation(self) -> None:
        qs = urllib.parse.urlencode({"symbol": "EURUSD", "timeframe": "1h"})
        code, body = self.req("GET", f"/api/v1/market/candles?{qs}")
        err = body.get("error", {})
        ok = code == 400 and err.get("code") == "UNSUPPORTED_TIMEFRAME"
        self.check("live: intraday 1h → 400 UNSUPPORTED_TIMEFRAME (no interpolation)", ok,
                   f"HTTP {code}, code={err.get('code')}, supported={err.get('detail', {}).get('supported')}")

        code, body = self.req("GET", "/api/v1/market/quote?symbol=DXY")
        q = body.get("data", {})
        ok = code == 200 and q.get("status") == "UNAVAILABLE" and q.get("price") is None
        self.check("live: DXY quote UNAVAILABLE, price=null", ok,
                   f"HTTP {code}, status={q.get('status')}, price={q.get('price')}, mid={q.get('mid')}")

        code, body = self.req("GET", "/api/v1/providers/status")
        names = [r["name"] for r in body.get("data", [])]
        ok = code == 200 and not any("demo" in n.lower() for n in names)
        self.check("live: providers/status contains no demo provider", ok,
                   f"HTTP {code}, names={names}")

        qs = urllib.parse.urlencode({"symbol": "EURUSD", "timeframe": "1D", "limit": 5})
        code, body = self.req("GET", f"/api/v1/market/candles?{qs}")
        prov = body.get("data", {}).get("provenance", {})
        ok = (code == 200 and prov.get("status") == "REFERENCE"
              and prov.get("ohlc_construction") == "flat")
        self.check("live: 1D REFERENCE, flat OHLC, volume null", ok,
                   f"HTTP {code}, status={prov.get('status')}, ohlc={prov.get('ohlc_construction')}, "
                   f"provider={prov.get('provider')}")

    def demo_consistency(self) -> None:
        code, body = self.req("GET", "/api/v1/providers/status")
        names = [r["name"] for r in body.get("data", [])]
        ok = code == 200 and "demo" in names
        self.check("demo: providers/status lists demo provider", ok, f"HTTP {code}, names={names}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:8030")
    ap.add_argument("--mode", choices=["demo", "live"], default="demo")
    args = ap.parse_args()
    audit = Audit(args.base, args.mode)
    return audit.run()


if __name__ == "__main__":
    sys.exit(main())
