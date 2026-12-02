/* Pure technical-indicator helpers (no I/O). Operate on plain arrays so they are unit-testable. */

export interface SeriesPoint {
  t: string
  v: number
}

export interface CandleLike {
  t: string
  o: number
  h: number
  l: number
  c: number
}

export function sma(values: number[], period: number): (number | null)[] {
  const out: (number | null)[] = new Array(values.length).fill(null)
  let sum = 0
  for (let i = 0; i < values.length; i++) {
    sum += values[i]
    if (i >= period) sum -= values[i - period]
    if (i >= period - 1) out[i] = sum / period
  }
  return out
}

export function ema(values: number[], period: number): (number | null)[] {
  const out: (number | null)[] = new Array(values.length).fill(null)
  if (values.length < period) return out
  const k = 2 / (period + 1)
  let seed = 0
  for (let i = 0; i < period; i++) seed += values[i]
  let prev = seed / period
  out[period - 1] = prev
  for (let i = period; i < values.length; i++) {
    prev = values[i] * k + prev * (1 - k)
    out[i] = prev
  }
  return out
}

export function rsi(closes: number[], period = 14): (number | null)[] {
  const out: (number | null)[] = new Array(closes.length).fill(null)
  if (closes.length <= period) return out
  let gain = 0
  let loss = 0
  for (let i = 1; i <= period; i++) {
    const diff = closes[i] - closes[i - 1]
    if (diff > 0) gain += diff
    else loss -= diff
  }
  let avgGain = gain / period
  let avgLoss = loss / period
  out[period] = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss)
  for (let i = period + 1; i < closes.length; i++) {
    const diff = closes[i] - closes[i - 1]
    avgGain = (avgGain * (period - 1) + Math.max(diff, 0)) / period
    avgLoss = (avgLoss * (period - 1) + Math.max(-diff, 0)) / period
    out[i] = avgLoss === 0 ? 100 : 100 - 100 / (1 + avgGain / avgLoss)
  }
  return out
}

export interface MacdResult {
  macd: (number | null)[]
  signal: (number | null)[]
  hist: (number | null)[]
}

export function macd(closes: number[], fast = 12, slow = 26, signalPeriod = 9): MacdResult {
  const emaFast = ema(closes, fast)
  const emaSlow = ema(closes, slow)
  const macdLine = closes.map((_, i) =>
    emaFast[i] !== null && emaSlow[i] !== null ? (emaFast[i] as number) - (emaSlow[i] as number) : null,
  )
  const validIdx = macdLine.map((v, i) => (v === null ? -1 : i)).filter((i) => i >= 0)
  const signalRaw: (number | null)[] = new Array(closes.length).fill(null)
  if (validIdx.length > 0) {
    const seed: number[] = []
    for (const i of validIdx) seed.push(macdLine[i] as number)
    const sEma = ema(seed, signalPeriod)
    validIdx.forEach((orig, j) => {
      signalRaw[orig] = sEma[j]
    })
  }
  const hist = closes.map((_, i) =>
    macdLine[i] !== null && signalRaw[i] !== null ? (macdLine[i] as number) - (signalRaw[i] as number) : null,
  )
  return { macd: macdLine, signal: signalRaw, hist }
}

export function atr(candles: CandleLike[], period = 14): (number | null)[] {
  const out: (number | null)[] = new Array(candles.length).fill(null)
  if (candles.length < period + 1) return out
  const tr: number[] = [0]
  for (let i = 1; i < candles.length; i++) {
    const cur = candles[i]
    const prev = candles[i - 1]
    tr.push(Math.max(cur.h - cur.l, Math.abs(cur.h - prev.c), Math.abs(cur.l - prev.c)))
  }
  let seed = 0
  for (let i = 1; i <= period; i++) seed += tr[i]
  let prev = seed / period
  out[period] = prev
  for (let i = period + 1; i < candles.length; i++) {
    prev = (prev * (period - 1) + tr[i]) / period
    out[i] = prev
  }
  return out
}

export interface BollingerResult {
  middle: (number | null)[]
  upper: (number | null)[]
  lower: (number | null)[]
}

export function bollinger(closes: number[], period = 20, mult = 2): BollingerResult {
  const middle = sma(closes, period)
  const upper: (number | null)[] = new Array(closes.length).fill(null)
  const lower: (number | null)[] = new Array(closes.length).fill(null)
  for (let i = period - 1; i < closes.length; i++) {
    const slice = closes.slice(i - period + 1, i + 1)
    const mean = slice.reduce((a, b) => a + b, 0) / period
    const variance = slice.reduce((a, b) => a + (b - mean) ** 2, 0) / period
    const sd = Math.sqrt(variance)
    upper[i] = mean + mult * sd
    lower[i] = mean - mult * sd
  }
  return { middle, upper, lower }
}

function pearson(a: number[], b: number[]): number | null {
  const n = a.length
  if (n < 2) return null
  const ma = a.reduce((x, y) => x + y, 0) / n
  const mb = b.reduce((x, y) => x + y, 0) / n
  let cov = 0
  let va = 0
  let vb = 0
  for (let i = 0; i < n; i++) {
    const da = a[i] - ma
    const db = b[i] - mb
    cov += da * db
    va += da * da
    vb += db * db
  }
  if (va === 0 || vb === 0) return null
  return cov / Math.sqrt(va * vb)
}

/** Rolling Pearson correlation over a fixed window; null until the window fills. */
export function rollingCorrelation(a: number[], b: number[], window: number): (number | null)[] {
  const out: (number | null)[] = new Array(a.length).fill(null)
  for (let i = window - 1; i < a.length; i++) {
    out[i] = pearson(a.slice(i - window + 1, i + 1), b.slice(i - window + 1, i + 1))
  }
  return out
}

/** Log returns used for correlation (per API note: computed on log returns, not prices). */
export function logReturns(prices: number[]): number[] {
  const out: number[] = []
  for (let i = 1; i < prices.length; i++) {
    if (prices[i] > 0 && prices[i - 1] > 0) out.push(Math.log(prices[i] / prices[i - 1]))
    else out.push(NaN)
  }
  return out
}
