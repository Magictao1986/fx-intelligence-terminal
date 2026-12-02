import type { ApiErrorBody, ApiResult, EnvelopeMeta } from './types'

const BASE = (import.meta.env.VITE_API_BASE as string | undefined) ?? ''

export class ApiError extends Error {
  code: string
  detail: unknown
  httpStatus: number

  constructor(code: string, message: string, detail: unknown, httpStatus: number) {
    super(message)
    this.name = 'ApiError'
    this.code = code
    this.detail = detail
    this.httpStatus = httpStatus
  }
}

function buildUrl(path: string, params?: Record<string, string | number | undefined>): string {
  const url = new URL(BASE + path, window.location.origin)
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== null && v !== '') url.searchParams.set(k, String(v))
    }
  }
  return url.toString()
}

async function parseBody(res: Response): Promise<unknown> {
  const text =
    typeof res.text === 'function'
      ? await res.text()
      : JSON.stringify(await res.json().catch(() => null))
  if (!text) return null
  try {
    return JSON.parse(text)
  } catch {
    return null
  }
}

/**
 * Unified fetch: parses the standard envelope, attaches `meta` to the result,
 * and converts `{error}` bodies into typed ApiError with code.
 */
export async function request<T>(
  path: string,
  options: {
    method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
    params?: Record<string, string | number | undefined>
    body?: unknown
  } = {},
): Promise<ApiResult<T>> {
  const { method = 'GET', params, body } = options
  const headers: Record<string, string> = { Accept: 'application/json' }
  let payload: BodyInit | undefined
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(body)
  }

  const res = await fetch(buildUrl(path, params), {
    method,
    headers,
    body: payload,
  })

  const raw = await parseBody(res)

  if (!res.ok) {
    const err = (raw as { error?: ApiErrorBody } | null)?.error
    throw new ApiError(
      err?.code ?? 'INTERNAL_ERROR',
      err?.message ?? `Request failed (HTTP ${res.status})`,
      err?.detail,
      res.status,
    )
  }

  const envelope = (raw ?? {}) as { data?: T; meta?: Partial<EnvelopeMeta> }
  const meta: EnvelopeMeta = {
    status: envelope.meta?.status ?? 'UNAVAILABLE',
    provider: envelope.meta?.provider ?? 'unknown',
    generated_at: envelope.meta?.generated_at ?? '',
    warnings: envelope.meta?.warnings ?? [],
    status_counts: envelope.meta?.status_counts,
    capabilities: envelope.meta?.capabilities,
  }
  return { data: (envelope.data as T) ?? (null as T), meta }
}

export const api = {
  get: <T>(path: string, params?: Record<string, string | number | undefined>) =>
    request<T>(path, { method: 'GET', params }),
  post: <T>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body }),
  put: <T>(path: string, body?: unknown) => request<T>(path, { method: 'PUT', body }),
  del: <T>(path: string, params?: Record<string, string | number | undefined>) =>
    request<T>(path, { method: 'DELETE', params }),
}
