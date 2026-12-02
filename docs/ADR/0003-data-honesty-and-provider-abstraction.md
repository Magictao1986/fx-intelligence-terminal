# ADR-0003 — Data honesty first: status enum, capability matrix, no synthetic candles

* Status: Accepted (highest-priority constraint)
* Date: 2026-12-02
* Deciders: A0

## Context
Free FX data is heterogeneous: ECB reference rates are daily, delayed, and not tradable prices;
Twelve Data free tier is delayed and capped; DXY and XAUUSD are usually paid. A dashboard that
silently fills gaps with interpolated or derived numbers destroys the product's credibility.

## Decision
1. Every quote, candle series and analysis row carries `Provenance` with
   `provider, timeframe, price_type, status, is_simulated, is_aggregated, source_timestamp,
   received_timestamp, license/note`.
2. Status vocabulary is closed: `LIVE | DELAYED | EOD | REFERENCE | HISTORICAL | SIMULATED |
   UNAVAILABLE`. No synonyms, no free text in that field.
3. Provider declares a **capability matrix** (symbols × timeframes, native vs aggregated) which the
   backend exposes at `/api/v1/market/instruments` `meta.capabilities` and
   `/api/v1/providers/status`. Unsupported timeframe ⇒ HTTP 400 `UNSUPPORTED_TIMEFRAME`, never data.
4. Aggregation is allowed only from complete real candles of a lower timeframe, strictly increasing
   UTC buckets, and only when the bucket is fully covered; result is `is_aggregated=true` with
   `aggregated_from` recorded.
5. OHLC from a single-value source (ECB) is admitted only with `ohlc_construction="flat"` and a
   warning; it is labelled `REFERENCE`, never `LIVE`.
6. `DXY`/`XAUUSD` without a real feed are `UNAVAILABLE` with `price=null`. A derived strength metric
   may be exposed only as "USD Basket Strength" and never named or rendered as DXY.
7. `DemoProvider` is a separate class, fixed seed, `is_simulated=true`, excluded whenever
   `DATA_MODE=live`; frontend shows a persistent banner in demo mode.
8. Volume is `null` unless truly provided; charts hide the volume pane when all volumes are null.
9. Unknown licensing ⇒ `license_note` says UNKNOWN; nothing is described as "commercial use OK".

## Consequences
* Some widgets legitimately show "UNAVAILABLE" on a key-less install — this is a feature.
* Frontend must implement four states (loading/empty/error/unavailable) and a status badge
  everywhere; enforced during A6 review and A8 audit.
* Quant models must accept and report degraded inputs (`quality`, `sample_size`) rather than
  silently upgrading them.

## Alternatives rejected
* Filling gaps by interpolation: violates the core constraint, produces fake intraday candles.
* Hiding timestamps/latency to look "real-time": dishonest and unverifiable.
