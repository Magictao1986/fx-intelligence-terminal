import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { StatusBadge } from '@/components/StatusBadge'
import { DATA_STATUSES } from '@/api/types'

describe('StatusBadge', () => {
  it.each(DATA_STATUSES)('renders %s with icon and text label', (status) => {
    render(<StatusBadge status={status} provider="frankfurter" asOf="2026-12-02T03:00:00Z" />)
    expect(screen.getByText(status)).toBeInTheDocument()
    expect(screen.getByLabelText(`数据状态：${status}`)).toBeInTheDocument()
  })

  it('falls back to UNAVAILABLE for unknown status', () => {
    render(<StatusBadge status={'UNKNOWN'} />)
    expect(screen.getByText('UNAVAILABLE')).toBeInTheDocument()
  })
})
