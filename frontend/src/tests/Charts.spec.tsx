import { render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import Charts from '@/pages/Charts'

vi.mock('@/components/charts/ChartPanel', () => ({
  ChartPanel: ({ symbol }: { symbol: string }) => <div data-testid="chart-panel">{symbol}</div>,
}))

describe('Charts layout', () => {
  it('provides four independent symbols for the default 2x2 grid', () => {
    render(<Charts />)
    expect(screen.getAllByTestId('chart-panel')).toHaveLength(4)
    expect(screen.getByText('XAUUSD')).toBeInTheDocument()
  })
})
