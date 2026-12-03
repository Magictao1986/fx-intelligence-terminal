import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import Strength from '@/pages/Strength'

const captured = vi.hoisted(() => ({ queries: [] as Array<{ enabled?: boolean; queryKey: readonly unknown[] }> }))

const currencies = [
  { currency: 'USD', strength: 0.004, rank: 1, change: null, change_comparable: false, change_reason: 'COVERAGE_SET_CHANGED', confidence: 0.4, sample_size: 100, quality: 'OK' },
  { currency: 'EUR', strength: -0.004, rank: 2, change: null, change_comparable: false, change_reason: 'COVERAGE_SET_CHANGED', confidence: 0.4, sample_size: 100, quality: 'OK' },
]

vi.mock('@/api/hooks', () => ({
  queryKeys: { strength: (tf: string) => ['strength', tf] as const },
  useStrength: () => ({
    data: {
      data: { timeframe: '1D', as_of: '2026-12-02T00:00:00Z', method: 'wls-log-return', constraint: 'sum(S)=0',
        currencies, constraint_sum: 0, pairs_used: 6, updated_at: '2026-12-02T00:00:00Z',
        source: { provider: 'twelvedata', status: 'DELAYED' } },
      meta: { status: 'DELAYED', provider: 'twelvedata', generated_at: '2026-12-02T00:00:00Z', warnings: [] },
    },
    isLoading: false, isError: false, error: null,
  }),
}))
vi.mock('@/api/client', () => ({ api: { get: vi.fn() } }))
vi.mock('@/store/capabilities', () => ({ useCapabilityStore: () => ({ isSupported: () => true }) }))
vi.mock('@tanstack/react-query', () => ({
  useQueries: (arg: { queries: Array<{ enabled?: boolean; queryKey: readonly unknown[] }> }) => {
    captured.queries = arg.queries
    return arg.queries.map(() => ({ data: undefined }))
  },
}))
vi.mock('@/components/charts/EChart', () => ({ EChart: () => <div data-testid="chart" /> }))

describe('Strength page period budget', () => {
  it('loads only the active timeframe by default', () => {
    render(<Strength />)
    const enabled = captured.queries.filter((q) => q.enabled)
    expect(captured.queries).toHaveLength(6)
    expect(enabled).toHaveLength(1)
    expect(enabled[0].queryKey).toEqual(['strength', '1D'])
  })

  it('labels the comparison card with the number of loaded periods', () => {
    render(<Strength />)
    expect(screen.getByText('跨周期对比（当前仅 1 个周期：1D）')).toBeInTheDocument()
    // The old copy promised a cross-period snapshot while plotting one point.
    expect(screen.queryByText('强弱曲线（跨周期快照）')).not.toBeInTheDocument()
  })
})
