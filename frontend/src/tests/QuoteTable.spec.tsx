import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { QuoteTable } from '@/components/widgets/QuoteTable'
import type { Quote } from '@/api/types'

const base: Quote = {
  symbol: 'EURUSD',
  price: 1.0907,
  bid: null,
  ask: null,
  mid: 1.0907,
  change: 0.0012,
  change_pct: 0.11,
  provider: 'frankfurter',
  timeframe: '1D',
  price_type: 'mid',
  status: 'REFERENCE',
  is_simulated: false,
  is_aggregated: false,
  source_timestamp: null,
  received_timestamp: null,
}

describe('watchlist / quote table rendering', () => {
  it('renders symbol, formatted price and status badge', () => {
    render(<QuoteTable quotes={[base]} />)
    expect(screen.getByText('EURUSD')).toBeInTheDocument()
    expect(screen.getByText('1.09070')).toBeInTheDocument()
    expect(screen.getByText('REFERENCE')).toBeInTheDocument()
  })

  it('renders multiple rows', () => {
    const jpy: Quote = { ...base, symbol: 'USDJPY', price: 149.5, change_pct: -0.05 }
    render(<QuoteTable quotes={[base, jpy]} />)
    expect(screen.getByText('USDJPY')).toBeInTheDocument()
    expect(screen.getByText('149.500')).toBeInTheDocument()
  })
})
