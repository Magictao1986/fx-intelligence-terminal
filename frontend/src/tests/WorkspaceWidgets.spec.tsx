import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { WorkspaceWidgetBody } from '@/components/widgets/WorkspaceWidgets'

vi.mock('@/api/hooks', () => ({
  useVolatility: () => ({ data: { data: [{ symbol: 'EURUSD', atr_pct: .1, hv_percentile: null }] } }),
  useStrength: () => ({ data: { data: { currencies: [{ currency: 'CAD', strength: null }] } } }),
  useQuotes: () => ({ data: { data: [] } }), useQuote: () => ({}), useCorrelation: () => ({}), useMacroSeries: () => ({}),
}))

describe('Workspace widgets', () => {
  it('does not call toFixed on a missing HV percentile', () => {
    render(<WorkspaceWidgetBody type="volatility" />)
    expect(screen.getByText('P—')).toBeInTheDocument()
  })
  it('does not treat an unidentifiable currency as zero strength', () => {
    render(<WorkspaceWidgetBody type="strength" />)
    expect(screen.getByText('CAD')).toBeInTheDocument()
    expect(screen.getByText('—')).toBeInTheDocument()
  })
})
