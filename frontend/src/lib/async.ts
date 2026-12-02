import type { UseQueryResult } from '@tanstack/react-query'
import type { BoundaryStatus } from '@/components/AsyncBoundary'

/** Map a TanStack Query result onto the four-state AsyncBoundary status. */
export function boundaryStatus<T>(
  q: UseQueryResult<{ data: T; meta: unknown }, unknown>,
  isEmpty?: (data: T) => boolean,
): BoundaryStatus {
  if (q.isLoading) return 'loading'
  if (q.isError) return 'error'
  const data = q.data?.data
  if (data === null || data === undefined) return 'unavailable'
  const provenance = (data as { provenance?: { status?: string } } | null)?.provenance
  if (provenance?.status === 'UNAVAILABLE') return 'unavailable'
  if (isEmpty && isEmpty(data)) return 'empty'
  return 'ready'
}

export function boundaryError(q: UseQueryResult<unknown, unknown>) {
  const e = q.error as { message?: string; code?: string } | null
  return e ? { message: e.message ?? '未知错误', code: e.code } : null
}
