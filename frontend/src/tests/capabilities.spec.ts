import { describe, it, expect, beforeEach } from 'vitest'
import { useCapabilityStore } from '@/store/capabilities'

describe('capability matrix', () => {
  beforeEach(() => {
    useCapabilityStore.getState().setCapabilities({
      EURUSD: { timeframes: ['1D', '1W'], native: ['1D'], aggregated: ['1W'], provider: 'frankfurter', status: 'REFERENCE' },
      DXY: { timeframes: [], native: [], aggregated: [], provider: null, status: 'UNAVAILABLE' },
    })
  })

  it('marks unsupported timeframes as disabled', () => {
    const store = useCapabilityStore.getState()
    expect(store.isSupported('EURUSD', '1h')).toBe(false)
    expect(store.isSupported('EURUSD', '1D')).toBe(true)
    expect(store.isSupported('DXY', '1D')).toBe(false)
  })

  it('reports per-symbol status', () => {
    const store = useCapabilityStore.getState()
    expect(store.statusOf('DXY')).toBe('UNAVAILABLE')
    expect(store.timeframesOf('EURUSD')).toEqual(['1D', '1W'])
  })
})
