import { useEffect } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api } from './client'
import { useCapabilityStore } from '@/store/capabilities'
import type {
  CandleSeries,
  CorrelationResult,
  CotResult,
  HealthInfo,
  Instrument,
  MacroObservationsResult,
  MacroSeries,
  ProviderStatus,
  Quote,
  StrengthResult,
  VolatilityRow,
  Watchlist,
  Workspace,
} from './types'

const STALE = 30_000

export const queryKeys = {
  health: ['health'] as const,
  providers: ['providers'] as const,
  instruments: ['instruments'] as const,
  quotes: (symbols?: string) => ['quotes', symbols ?? 'default'] as const,
  quote: (symbol: string) => ['quote', symbol] as const,
  candles: (symbol: string, tf: string, limit: number) => ['candles', symbol, tf, limit] as const,
  strength: (tf: string) => ['strength', tf] as const,
  correlation: (sym: string, win: number, method: string) => ['correlation', sym, win, method] as const,
  volatility: (tf: string, win: number) => ['volatility', tf, win] as const,
  macroSeries: ['macro-series'] as const,
  macroObs: (id: string) => ['macro-obs', id] as const,
  cot: ['cot'] as const,
  watchlist: ['watchlist'] as const,
  workspaces: ['workspaces'] as const,
}

export function useHealth() {
  return useQuery({
    queryKey: queryKeys.health,
    queryFn: () => api.get<HealthInfo>('/api/v1/health'),
    staleTime: STALE,
    retry: 1,
  })
}

export function useProviders() {
  return useQuery({
    queryKey: queryKeys.providers,
    queryFn: () => api.get<ProviderStatus[]>('/api/v1/providers/status'),
    staleTime: STALE,
    retry: 1,
  })
}

/** Loads the instrument list and stores the timeframe capability matrix in the store. */
export function useInstruments() {
  const setCapabilities = useCapabilityStore((s) => s.setCapabilities)
  const query = useQuery({
    queryKey: queryKeys.instruments,
    queryFn: () => api.get<Instrument[]>('/api/v1/market/instruments'),
    staleTime: 60_000,
    retry: 1,
  })
  useEffect(() => {
    if (query.data?.meta.capabilities) setCapabilities(query.data.meta.capabilities)
  }, [query.data, setCapabilities])
  return query
}

export function useQuote(symbol: string) {
  return useQuery({
    queryKey: queryKeys.quote(symbol),
    queryFn: () => api.get<Quote>('/api/v1/market/quote', { symbol }),
    staleTime: STALE,
    retry: 1,
    enabled: !!symbol,
  })
}

export function useQuotes(symbols: string[]) {
  const joined = symbols.join(',')
  return useQuery({
    queryKey: queryKeys.quotes(joined),
    queryFn: () => api.get<Quote[]>('/api/v1/market/quotes', { symbols: joined || undefined }),
    staleTime: STALE,
    retry: 1,
  })
}

export function useCandles(symbol: string, timeframe: string, limit = 300) {
  return useQuery({
    queryKey: queryKeys.candles(symbol, timeframe, limit),
    queryFn: () => api.get<CandleSeries>('/api/v1/market/candles', { symbol, timeframe, limit }),
    staleTime: STALE,
    retry: 1,
    enabled: !!symbol && !!timeframe,
  })
}

export function useStrength(timeframe: string) {
  return useQuery({
    queryKey: queryKeys.strength(timeframe),
    queryFn: () => api.get<StrengthResult>('/api/v1/currency-strength', { timeframe }, 260_000),
    staleTime: STALE,
    retry: 1,
  })
}

export function useCorrelation(symbols: string[], window: number, method: 'pearson' | 'spearman') {
  const joined = symbols.join(',')
  return useQuery({
    queryKey: queryKeys.correlation(joined, window, method),
    queryFn: () =>
      api.get<CorrelationResult>('/api/v1/correlation', { symbols: joined, window, method }, 260_000),
    staleTime: STALE,
    retry: 1,
    enabled: symbols.length >= 2,
  })
}

export function useVolatility(timeframe: string, window: number) {
  return useQuery({
    queryKey: queryKeys.volatility(timeframe, window),
    queryFn: () => api.get<VolatilityRow[]>('/api/v1/volatility', { timeframe, window }, 260_000),
    staleTime: STALE,
    retry: 1,
  })
}

export function useMacroSeries() {
  return useQuery({
    queryKey: queryKeys.macroSeries,
    queryFn: () => api.get<MacroSeries[]>('/api/v1/macro/series'),
    staleTime: STALE,
    retry: 1,
  })
}

export function useMacroObservations(seriesId: string, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.macroObs(seriesId),
    queryFn: () => api.get<MacroObservationsResult>('/api/v1/macro/observations', { series_id: seriesId }),
    staleTime: STALE,
    retry: 1,
    enabled: enabled && !!seriesId,
  })
}

export function useCot() {
  return useQuery({
    queryKey: queryKeys.cot,
    queryFn: () => api.get<CotResult>('/api/v1/cot'),
    staleTime: STALE,
    retry: 1,
  })
}

export function useWatchlist() {
  return useQuery({
    queryKey: queryKeys.watchlist,
    queryFn: () => api.get<Watchlist>('/api/v1/watchlist'),
    staleTime: STALE,
    retry: 1,
  })
}

export function useAddWatchlist() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (symbol: string) => api.post<Watchlist>('/api/v1/watchlist', { symbol }),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.watchlist }),
  })
}

export function useRemoveWatchlist() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (symbol: string) => api.del<{ deleted: boolean }>('/api/v1/watchlist', { symbol }),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.watchlist }),
  })
}

export function useReorderWatchlist() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (symbols: string[]) => api.put<Watchlist>('/api/v1/watchlist/order', { symbols }),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.watchlist }),
  })
}

export function useWorkspaces() {
  return useQuery({
    queryKey: queryKeys.workspaces,
    queryFn: () => api.get<Workspace[]>('/api/v1/workspaces'),
    staleTime: STALE,
    retry: 1,
  })
}

export function useSaveWorkspace() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (payload: Partial<Workspace> & { name: string; layout_mode: 'terminal' | 'modern' }) =>
      payload.id
        ? api.put<Workspace>(`/api/v1/workspaces/${payload.id}`, payload)
        : api.post<Workspace>('/api/v1/workspaces', payload),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.workspaces }),
  })
}

export function useDeleteWorkspace() {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: (id: string) => api.del<{ deleted: boolean }>(`/api/v1/workspaces/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: queryKeys.workspaces }),
  })
}
