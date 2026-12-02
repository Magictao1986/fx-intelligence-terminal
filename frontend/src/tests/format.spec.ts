import { describe, it, expect } from 'vitest'
import { formatPrice, formatPct, fxPrecision, changeTone, toneClass } from '@/lib/format'

describe('number formatting', () => {
  it('FX pairs use 5dp, JPY pairs 3dp', () => {
    expect(fxPrecision('EURUSD')).toBe(5)
    expect(fxPrecision('USDJPY')).toBe(3)
    expect(formatPrice(1.0907, 'EURUSD')).toBe('1.09070')
    expect(formatPrice(149.5, 'USDJPY')).toBe('149.500')
  })

  it('null/undefined price renders em dash', () => {
    expect(formatPrice(null)).toBe('—')
    expect(formatPrice(undefined, 'EURUSD')).toBe('—')
  })

  it('percentage signs and null', () => {
    expect(formatPct(0.11)).toBe('+0.11%')
    expect(formatPct(-0.05)).toBe('-0.05%')
    expect(formatPct(null)).toBe('—')
  })

  it('change tone maps up/down/flat', () => {
    expect(changeTone(1)).toBe('up')
    expect(changeTone(-1)).toBe('down')
    expect(changeTone(0)).toBe('flat')
    expect(changeTone(null)).toBe('flat')
    expect(toneClass('up')).toBe('text-up')
    expect(toneClass('down')).toBe('text-down')
  })
})
