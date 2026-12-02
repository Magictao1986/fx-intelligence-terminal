# ADR-0005 — Quantitative model choices

* Status: Accepted
* Date: 2026-12-02
* Deciders: A0 (proposed by A3)

## Context
Currency strength must be derived from cross rates without contradicting the quoted pairs.
Correlation on price levels is spurious; volatility must be comparable across pairs with different
pip conventions; indicators must be verifiable against known samples.

## Decision
1. **Strength**: log-return model `r(A/B)_t = S_A,t − S_B,t + ε`, estimated per timestamp by
   weighted least squares over the available pair set, with the identifying constraint
   `Σ S = 0`. Reverse-quoted pairs are inverted *before* taking logs. Weights reflect data quality
   (reference/EOD < delayed < live) and are documented; output includes `confidence`, `sample_size`,
   `quality` and `constraint_sum` (must be ~0).
2. **Correlation**: Pearson and Spearman computed on **log returns**, time-aligned on a common UTC
   index with inner join, minimum overlap enforced (default 30 observations), windowed (20/50/100/
   200/custom). Prices are never used directly.
3. **Volatility**: ATR(14) in price units and percent of close; historical volatility = rolling
   stdev of log returns × √(annualisation factor: 252 for 1D, 52 for 1W, 12 for monthly-derived);
   percentile = rank of current HV within its own trailing history; cross-sectional rank per
   timeframe.
4. **Indicators**: EMA/SMA/RSI(14, Wilder)/MACD(12,26,9)/ATR(14, Wilder)/Bollinger(20,2σ),
   implemented in pandas/numpy with explicit NaN warm-up handling (no forward-fill of warm-up);
   each has a fixed-sample unit test.
5. **No look-ahead**: every function only reads data up to `t`; no centred windows, no negative
   shifts; macro series keep observation date and release date separate so release-date filtering is
   possible.

## Consequences
* Strength is defined only where enough pairs of a timestamp exist; rows with < 12 pairs are
  flagged `quality="LOW"`.
* All quant code is pure and network-free ⇒ identical behaviour in demo and live mode.
* `docs/QUANT_MODELS.md` documents math, inputs/outputs, edge cases, and known limitations.

## Alternatives rejected
* Simple average of pair returns per currency: ignores the constraint and double-counts.
* Correlation on price levels: statistically invalid for non-stationary series.
