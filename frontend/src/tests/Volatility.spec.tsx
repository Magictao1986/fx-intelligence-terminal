import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import Volatility from '@/pages/Volatility'

const captured = vi.hoisted(() => ({ queries: [] as Array<{ enabled?: boolean; queryKey: readonly unknown[] }> }))

vi.mock('@/api/hooks', () => ({
  useVolatility: () => ({ data: { data: [{ symbol: 'EURUSD', timeframe: '1D', atr: .001, atr_pct: .1,
    hv_annualized: .08, hv_percentile: null, rank: 1, change: 0, window: 20, sample_size: 100,
    as_of: '2026-12-01T00:00:00Z', status: 'REFERENCE', provider: 'frankfurter' }], meta: { status: 'REFERENCE', provider: 'frankfurter' } } }),
}))
vi.mock('@/store/capabilities', () => ({ useCapabilityStore: () => ({ isSupported: () => true }) }))
vi.mock('@tanstack/react-query', () => ({
  useQueries: (arg: { queries: Array<{ enabled?: boolean; queryKey: readonly unknown[] }> }) => {
    captured.queries = arg.queries
    return arg.queries.map(() => ({ data: undefined }))
  },
}))
vi.mock('@/components/charts/EChart', () => ({ EChart: () => <div data-testid="chart" /> }))

describe('Volatility page', () => {
  it('renders an unavailable percentile as a dash and labels the rank', () => {
    render(<Volatility />)
    expect(screen.getByText('—')).toBeInTheDocument()
    expect(screen.getByText('HV Rank')).toBeInTheDocument()
  })

  it('does not fan out to every timeframe on first mount', () => {
    render(<Volatility />)
    const enabled = captured.queries.filter((q) => q.enabled)
    // Six supported timeframes exist, but only the active one may load: a
    // page open must not turn into 6x28 upstream pair requests.
    expect(captured.queries).toHaveLength(6)
    expect(enabled).toHaveLength(1)
    expect(enabled[0].queryKey).toEqual(['volatility', '1D', 20])
  })
})
