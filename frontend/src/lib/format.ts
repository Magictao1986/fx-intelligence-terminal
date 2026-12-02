/** Number formatting rules per docs/DESIGN_TOKENS.md: FX 5dp, JPY pairs 3dp. */

export function isJpyPair(symbol: string): boolean {
  return symbol.endsWith('JPY')
}

export function fxPrecision(symbol: string): number {
  if (isJpyPair(symbol)) return 3
  if (symbol === 'DXY' || symbol === 'SPX' || symbol === 'NASDAQ') return 2
  return 5
}

export function formatPrice(value: number | null | undefined, symbol?: string): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const precision = symbol ? fxPrecision(symbol) : 5
  return value.toFixed(precision)
}

export function formatPct(value: number | null | undefined, signed = true): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const sign = signed && value > 0 ? '+' : ''
  return `${sign}${value.toFixed(2)}%`
}

export function formatChange(value: number | null | undefined, symbol?: string): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  const precision = symbol ? fxPrecision(symbol) : 5
  const sign = value > 0 ? '+' : ''
  return `${sign}${value.toFixed(precision)}`
}

export function formatNumber(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return '—'
  return value.toFixed(digits)
}

/** ISO-8601 UTC string -> short local timestamp. */
export function formatTimestamp(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
}

/** Direction class for change coloring: green up, red down (never decoration). */
export function changeTone(value: number | null | undefined): 'up' | 'down' | 'flat' {
  if (value === null || value === undefined || Number.isNaN(value)) return 'flat'
  if (value > 0) return 'up'
  if (value < 0) return 'down'
  return 'flat'
}

export function toneClass(tone: 'up' | 'down' | 'flat'): string {
  if (tone === 'up') return 'text-up'
  if (tone === 'down') return 'text-down'
  return 'text-ink2'
}
