import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import Volatility from '@/pages/Volatility'

vi.mock('@/api/hooks', () => ({
  useVolatility: () => ({ data: { data: [{ symbol: 'EURUSD', timeframe: '1D', atr: .001, atr_pct: .1,
    hv_annualized: .08, hv_percentile: null, rank: 1, change: 0, window: 20, sample_size: 100,
    as_of: '2026-12-01T00:00:00Z', status: 'REFERENCE', provider: 'frankfurter' }], meta: { status: 'REFERENCE', provider: 'frankfurter' } } }),
}))
vi.mock('@/store/capabilities', () => ({ useCapabilityStore: () => ({ isSupported: () => true }) }))
vi.mock('@tanstack/react-query', () => ({ useQueries: () => [{ data: new Map([['1D', [{ symbol: 'EURUSD', hv_percentile: null }]]]) }] }))
vi.mock('@/components/charts/EChart', () => ({ EChart: () => <div data-testid="chart" /> }))

describe('Volatility null contract', () => {
  it('renders an unavailable percentile as a dash and labels the rank', () => {
    render(<Volatility />)
    expect(screen.getByText('—')).toBeInTheDocument()
    expect(screen.getByText('HV Rank')).toBeInTheDocument()
  })
})
