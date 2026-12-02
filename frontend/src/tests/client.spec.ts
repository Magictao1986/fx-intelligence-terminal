import { describe, it, expect, vi, beforeEach } from 'vitest'
import { request, ApiError } from '@/api/client'

describe('api client', () => {
  beforeEach(() => vi.restoreAllMocks())

  it('parses the envelope and attaches meta', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          data: { a: 1 },
          meta: { status: 'REFERENCE', provider: 'frankfurter', generated_at: '2026-12-02T03:00:00Z', warnings: [] },
        }),
      }),
    )
    const res = await request<{ a: number }>('/api/v1/health')
    expect(res.data.a).toBe(1)
    expect(res.meta.provider).toBe('frankfurter')
    expect(res.meta.status).toBe('REFERENCE')
  })

  it('converts an error envelope into a typed ApiError with code', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 400,
        json: async () => ({
          error: { code: 'UNSUPPORTED_TIMEFRAME', message: "timeframe '1h' is not available", detail: { symbol: 'EURUSD' } },
        }),
      }),
    )
    await expect(request('/api/v1/market/candles')).rejects.toMatchObject({
      code: 'UNSUPPORTED_TIMEFRAME',
      message: "timeframe '1h' is not available",
      httpStatus: 400,
    })
  })

  it('ApiError preserves detail and http status', () => {
    const e = new ApiError('NOT_FOUND', 'missing', { x: 1 }, 404)
    expect(e.code).toBe('NOT_FOUND')
    expect(e.httpStatus).toBe(404)
    expect(e.detail).toEqual({ x: 1 })
  })
})
