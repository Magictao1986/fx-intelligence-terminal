/* Domain types aligned verbatim with docs/API_SPEC.md (frozen). Do not rename fields. */

export type DataStatus =
  | 'LIVE'
  | 'DELAYED'
  | 'EOD'
  | 'REFERENCE'
  | 'HISTORICAL'
  | 'SIMULATED'
  | 'UNAVAILABLE'

export const DATA_STATUSES: DataStatus[] = [
  'LIVE',
  'DELAYED',
  'EOD',
  'REFERENCE',
  'HISTORICAL',
  'SIMULATED',
  'UNAVAILABLE',
]

export interface EnvelopeMeta {
  status: DataStatus
  provider: string
  generated_at: string
  warnings: string[]
  status_counts?: Record<string, number>
  capabilities?: CapabilitiesMap
}

export type CapabilityEntry = {
  timeframes: string[]
  native: string[]
  aggregated: string[]
  provider: string | null
  status: DataStatus
}

export type CapabilitiesMap = Record<string, CapabilityEntry>

export interface ApiErrorBody {
  code: string
  message: string
  detail?: unknown
}

export interface HealthInfo {
  status: string
  version: string
  mode: 'demo' | 'live' | string
  time_utc: string
  database: string
  providers: { name: string; healthy: boolean }[]
}

export interface Instrument {
  symbol: string
  kind: string
  base: string
  quote: string
  display_name: string
  enabled: boolean
  canonical: boolean
}

export interface ProviderStatus {
  name: string
  display_name: string
  enabled: boolean
  healthy: boolean
  last_check: string | null
  data_status: DataStatus
  requires_api_key: boolean
  capabilities: {
    timeframes: string[]
    native_timeframes: string[]
    aggregated_timeframes: string[]
    symbols: string[]
    realtime: boolean
    volume: boolean
  }
  limitations: string[]
  license_note?: string
  last_error: string | null
}

export interface Quote {
  symbol: string
  price: number | null
  bid: number | null
  ask: number | null
  mid: number | null
  change: number | null
  change_pct: number | null
  provider: string
  timeframe: string
  price_type: string
  status: DataStatus
  is_simulated: boolean
  is_aggregated: boolean
  source_timestamp: string | null
  received_timestamp: string | null
  note?: string
}

export interface Candle {
  t: string
  o: number
  h: number
  l: number
  c: number
  v: number | null
}

export interface CandleSeries {
  symbol: string
  timeframe: string
  count: number
  candles: Candle[]
  provenance: Provenance
}

export interface Provenance {
  symbol: string
  provider: string
  timeframe: string
  price_type: string
  status: DataStatus
  is_simulated: boolean
  is_aggregated: boolean
  aggregated_from: string | null
  source_timestamp: string | null
  received_timestamp: string | null
  ohlc_construction: string
  license?: string
  note?: string
}

export interface StrengthCurrency {
  currency: string
  strength: number | null
  rank: number | null
  change: number | null
  /** False when the identifiable currency set changed, so change is not comparable. */
  change_comparable?: boolean
  change_reason?: 'COVERAGE_SET_CHANGED' | 'NO_PREVIOUS_SAMPLE' | null
  confidence: number | null
  sample_size: number
  quality: string
}

export interface StrengthResult {
  timeframe: string
  as_of: string
  method: string
  constraint: string
  currencies: StrengthCurrency[]
  constraint_sum: number
  pairs_used: number
  updated_at: string
  source: { provider: string; status: DataStatus }
}

export interface CorrelationResult {
  symbols: string[]
  window: number
  method: 'pearson' | 'spearman'
  timeframe: string
  matrix: number[][]
  sample_size: number
  as_of: string
  note: string
}

export interface VolatilityRow {
  symbol: string
  timeframe: string
  atr: number
  atr_pct: number
  hv_annualized: number
  hv_percentile: number | null
  rank: number
  change: number
  window: number
  sample_size: number
  as_of: string
  status: DataStatus
  provider: string
}

export interface MacroSeries {
  series_id: string
  name: string
  country: string
  frequency: string
  unit: string
  source: string
  status: DataStatus
  requires_api_key: boolean
  last_observation_date: string | null
  last_release_date: string | null
  note: string | null
}

export interface MacroObservation {
  date: string
  value: number
  release_date: string | null
  is_revised: boolean
}

export interface MacroObservationsResult {
  series_id: string
  observations: MacroObservation[]
}

export interface CotItem {
  currency: string
  commercial_long: number
  commercial_short: number
  commercial_net: number
  noncommercial_long: number
  noncommercial_short: number
  noncommercial_net: number
  nonreportable_long: number
  nonreportable_short: number
  net_change_wow: number
  net_percentile: number | null
}

export interface CotResult {
  report_date: string
  release_date: string
  source: string
  status: DataStatus
  items: CotItem[]
}

export interface WatchlistItem {
  symbol: string
  sort_order: number
  added_at: string
}

export interface Watchlist {
  id: number
  name: string
  items: WatchlistItem[]
}

export interface Workspace {
  id: string
  name: string
  layout_mode: 'terminal' | 'modern'
  layout_json: { widgets: WorkspaceWidget[] }
  is_default: boolean
  created_at: string
  updated_at: string
}

export interface WorkspaceWidget {
  id: string
  type: string
  x: number
  y: number
  w: number
  h: number
  props: Record<string, unknown>
}

export type ApiResult<T> = { data: T; meta: EnvelopeMeta }
