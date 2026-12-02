import type { ReactNode } from 'react'
import { EmptyState } from './ui/EmptyState'
import { ErrorState } from './ui/ErrorState'
import { Skeleton } from './ui/Skeleton'

export type BoundaryStatus = 'loading' | 'empty' | 'error' | 'unavailable' | 'ready'

export interface BoundaryError {
  message: string
  code?: string
}

export interface AsyncBoundaryProps {
  status: BoundaryStatus
  error?: BoundaryError | null
  emptyMessage?: string
  unavailableReason?: string
  onRetry?: () => void
  children: ReactNode
}

/**
 * Four-state wrapper used around every data block:
 * loading / empty / error / unavailable / ready.
 */
export function AsyncBoundary({
  status,
  error,
  emptyMessage = '暂无数据',
  unavailableReason = '暂无可用数据源，无法展示该内容。',
  onRetry,
  children,
}: AsyncBoundaryProps) {
  if (status === 'loading') return <Skeleton />
  if (status === 'empty') return <EmptyState title={emptyMessage} />
  if (status === 'error')
    return (
      <ErrorState
        title="加载失败"
        message={error?.message ?? '未知错误'}
        code={error?.code}
        onRetry={onRetry}
      />
    )
  if (status === 'unavailable')
    return (
      <div
        className="flex min-h-[120px] flex-col items-center justify-center gap-2 rounded-term border border-dashed border-unavail px-4 py-6 text-center"
        role="status"
      >
        <span className="text-lg text-unavail" aria-hidden="true">—</span>
        <p className="text-sm font-medium text-unavail">暂无真实数据源</p>
        <p className="max-w-md text-xs text-inkMuted">{unavailableReason}</p>
      </div>
    )
  return <>{children}</>
}
