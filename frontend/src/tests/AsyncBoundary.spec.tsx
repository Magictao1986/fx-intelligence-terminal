import { render, screen } from '@testing-library/react'
import { describe, it, expect } from 'vitest'
import { AsyncBoundary } from '@/components/AsyncBoundary'

describe('AsyncBoundary four states', () => {
  it('loading renders a skeleton', () => {
    render(<AsyncBoundary status="loading">children</AsyncBoundary>)
    expect(screen.getByRole('status')).toBeInTheDocument()
  })

  it('empty renders the empty message', () => {
    render(<AsyncBoundary status="empty" emptyMessage="暂无报价">children</AsyncBoundary>)
    expect(screen.getByText('暂无报价')).toBeInTheDocument()
  })

  it('error renders message, code and retry', () => {
    render(
      <AsyncBoundary status="error" error={{ message: '网络异常', code: 'INTERNAL_ERROR' }} onRetry={() => undefined}>
        children
      </AsyncBoundary>,
    )
    expect(screen.getByText('网络异常')).toBeInTheDocument()
    expect(screen.getByText('INTERNAL_ERROR')).toBeInTheDocument()
    expect(screen.getByRole('alert')).toBeInTheDocument()
  })

  it('unavailable renders the reason without fake data', () => {
    render(<AsyncBoundary status="unavailable" unavailableReason="缺少 API Key">children</AsyncBoundary>)
    expect(screen.getByText('缺少 API Key')).toBeInTheDocument()
    expect(screen.getByText('暂无真实数据源')).toBeInTheDocument()
  })

  it('ready renders children', () => {
    render(<AsyncBoundary status="ready"><span>ok</span></AsyncBoundary>)
    expect(screen.getByText('ok')).toBeInTheDocument()
  })
})
