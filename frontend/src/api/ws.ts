import type { QueryClient } from '@tanstack/react-query'
import { queryKeys } from './hooks'
import type { Quote, StrengthResult } from './types'

/**
 * WebSocket layer: `/ws/market` for per-symbol quote pushes, `/ws/dashboard`
 * for aggregated pushes. Exponential backoff reconnect; updates flow into the
 * TanStack Query cache so REST-cached data stays fresh. Must not block first paint.
 */

let queryClient: QueryClient | null = null
let marketSocket: WebSocket | null = null
let dashboardSocket: WebSocket | null = null
let marketAttempt = 0
let dashboardAttempt = 0
let stopped = false
const subscribedSymbols = new Set<string>()

function wsUrl(path: string): string {
  const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  return `${proto}//${window.location.host}${path}`
}

function delay(attempt: number): number {
  return Math.min(1000 * 2 ** attempt, 30_000)
}

function applyQuote(quote: Quote) {
  if (!queryClient || !quote?.symbol) return
  queryClient.setQueryData(queryKeys.quote(quote.symbol), { data: quote, meta: undefined })
  // Merge into the bulk quotes cache if present.
  const all = queryClient.getQueryData<{ data: Quote[] }>(queryKeys.quotes())
  if (all?.data) {
    const idx = all.data.findIndex((q) => q.symbol === quote.symbol)
    const next = [...all.data]
    if (idx >= 0) next[idx] = quote
    else next.push(quote)
    queryClient.setQueryData(queryKeys.quotes(), { ...all, data: next })
  }
}

function connectMarket() {
  if (typeof WebSocket === 'undefined') return
  try {
    marketSocket = new WebSocket(wsUrl('/ws/market'))
  } catch {
    window.setTimeout(connectMarket, delay(marketAttempt++))
    return
  }
  marketSocket.onopen = () => {
    marketAttempt = 0
    if (subscribedSymbols.size > 0) {
      marketSocket?.send(
        JSON.stringify({ action: 'subscribe', symbols: [...subscribedSymbols] }),
      )
    }
  }
  marketSocket.onmessage = (ev) => {
    try {
      const msg = JSON.parse(ev.data as string)
      if (msg.type === 'quote' && msg.data) applyQuote(msg.data as Quote)
    } catch {
      /* ignore malformed frame */
    }
  }
  marketSocket.onclose = () => {
    if (stopped) return
    window.setTimeout(connectMarket, delay(marketAttempt++))
  }
  marketSocket.onerror = () => {
    if (!stopped) marketSocket?.close()
  }
}

function connectDashboard() {
  if (typeof WebSocket === 'undefined') return
  try {
    dashboardSocket = new WebSocket(wsUrl('/ws/dashboard'))
  } catch {
    window.setTimeout(connectDashboard, delay(dashboardAttempt++))
    return
  }
  dashboardSocket.onopen = () => {
    dashboardAttempt = 0
  }
  dashboardSocket.onmessage = (ev) => {
    if (!queryClient) return
    try {
      const msg = JSON.parse(ev.data as string)
      if (msg.type === 'dashboard' && msg.data) {
        const data = msg.data
        if (Array.isArray(data.quotes)) data.quotes.forEach(applyQuote)
        if (data.strength) {
          const strength = data.strength as StrengthResult
          queryClient.setQueryData(queryKeys.strength(strength.timeframe), {
            data: strength,
            meta: undefined,
          })
        }
      }
    } catch {
      /* ignore malformed frame */
    }
  }
  dashboardSocket.onclose = () => {
    if (stopped) return
    window.setTimeout(connectDashboard, delay(dashboardAttempt++))
  }
  dashboardSocket.onerror = () => {
    if (!stopped) dashboardSocket?.close()
  }
}

export function subscribeSymbols(symbols: string[]) {
  symbols.forEach((s) => subscribedSymbols.add(s))
  if (marketSocket?.readyState === WebSocket.OPEN) {
    marketSocket.send(JSON.stringify({ action: 'subscribe', symbols: [...symbols] }))
  }
}

export function initWs(client: QueryClient) {
  queryClient = client
  stopped = false
  connectMarket()
  connectDashboard()
  if (typeof window !== 'undefined') {
    window.addEventListener('beforeunload', closeWs, { once: true })
  }
}

export function closeWs() {
  stopped = true
  marketSocket?.close()
  dashboardSocket?.close()
  marketSocket = null
  dashboardSocket = null
}
