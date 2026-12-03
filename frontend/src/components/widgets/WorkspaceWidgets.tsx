import { useCorrelation, useQuotes, useStrength, useVolatility, useQuote, useMacroSeries } from '@/api/hooks'
import { MAJORS } from '@/lib/timeframes'
import { formatPrice, formatPct } from '@/lib/format'
import { StatusBadge } from '@/components/StatusBadge'

function MiniStrength() {
  const q = useStrength('1D')
  const currencies = q.data?.data?.currencies ?? []
  const max = Math.max(...currencies.flatMap((c) => c.strength == null ? [] : [Math.abs(c.strength)]), 1e-9)
  return (
    <div className="flex flex-col gap-1.5">
      {currencies.slice(0, 6).map((c) => (
        <div key={c.currency} className="flex items-center gap-2 text-xs">
          <span className="mono w-7 text-ink2">{c.currency}</span>
          <div className="h-2.5 flex-1 rounded-term bg-panelAlt">
            <div className={`h-full rounded-term ${c.strength != null && c.strength >= 0 ? 'bg-up' : 'bg-down'}`} style={{ width: `${((Math.abs(c.strength ?? 0)) / max) * 100}%` }} />
          </div>
          <span className="num w-14 text-right text-ink2">{c.strength == null ? '—' : c.strength.toFixed(3)}</span>
        </div>
      ))}
    </div>
  )
}

function MiniQuotes() {
  const q = useQuotes(MAJORS.slice(0, 5))
  return (
    <div className="flex flex-col gap-1">
      {(q.data?.data ?? []).map((quote) => (
        <div key={quote.symbol} className="flex items-center gap-2 text-xs row-terminal">
          <span className="mono text-ink">{quote.symbol}</span>
          <span className="num ml-auto text-ink2">{formatPrice(quote.price, quote.symbol)}</span>
          <span className={`num w-16 text-right ${(quote.change_pct ?? 0) >= 0 ? 'text-up' : 'text-down'}`}>{formatPct(quote.change_pct)}</span>
        </div>
      ))}
    </div>
  )
}

function MiniVolatility() {
  const q = useVolatility('1D', 20)
  return (
    <div className="flex flex-col gap-1">
      {(q.data?.data ?? []).slice(0, 6).map((r) => (
        <div key={r.symbol} className="flex items-center gap-2 text-xs row-terminal">
          <span className="mono text-ink">{r.symbol}</span>
          <span className="num ml-auto text-ink2">ATR {r.atr_pct.toFixed(2)}%</span>
          <span className="num w-14 text-right text-inkMuted">P{r.hv_percentile == null ? '—' : r.hv_percentile.toFixed(0)}</span>
        </div>
      ))}
    </div>
  )
}

function MiniAsset({ symbol }: { symbol: string }) {
  const q = useQuote(symbol)
  const unavailable = q.data?.data?.status === 'UNAVAILABLE' || q.data?.data?.price == null
  return (
    <div className="flex h-full flex-col items-center justify-center gap-1 text-center">
      {unavailable ? (
        <span className="text-sm text-unavail">暂无真实数据源</span>
      ) : (
        <>
          <span className="num text-xl text-ink">{formatPrice(q.data?.data?.price, symbol)}</span>
          <span className={`num text-xs ${(q.data?.data?.change_pct ?? 0) >= 0 ? 'text-up' : 'text-down'}`}>{formatPct(q.data?.data?.change_pct)}</span>
        </>
      )}
      <StatusBadge status={q.data?.data?.status} provider={q.data?.data?.provider} />
    </div>
  )
}

function MiniCorrelation() {
  const q = useCorrelation(MAJORS.slice(0, 3), 100, 'pearson')
  const syms = q.data?.data?.symbols ?? []
  const matrix = q.data?.data?.matrix ?? []
  return (
    <div className="grid grid-cols-3 gap-1">
      {matrix.flatMap((row, i) =>
        row.map((v, j) => (
          <div key={`${i}-${j}`} className="flex h-10 items-center justify-center rounded-term bg-panelAlt">
            <span className="num text-xs text-ink2">{v?.toFixed(2)}</span>
          </div>
        )),
      )}
      {syms.length === 0 ? <span className="text-xs text-inkMuted">暂无相关性数据</span> : null}
    </div>
  )
}

function MiniCalendar() {
  const q = useMacroSeries()
  return (
    <div className="flex flex-col gap-1">
      {(q.data?.data ?? []).slice(0, 6).map((s) => (
        <div key={s.series_id} className="flex items-center gap-2 text-xs row-terminal">
          <span className="min-w-0 flex-1 truncate text-ink2">{s.name}</span>
          <span className="mono text-inkMuted">{s.last_observation_date ?? '—'}</span>
          <StatusBadge status={s.status} />
        </div>
      ))}
    </div>
  )
}

export function WorkspaceWidgetBody({ type }: { type: string }) {
  switch (type) {
    case 'strength':
      return <MiniStrength />
    case 'quotes':
      return <MiniQuotes />
    case 'volatility':
      return <MiniVolatility />
    case 'dxy':
      return <MiniAsset symbol="DXY" />
    case 'xau':
      return <MiniAsset symbol="XAUUSD" />
    case 'correlation-heatmap':
      return <MiniCorrelation />
    case 'calendar':
      return <MiniCalendar />
    default:
      return <span className="text-xs text-inkMuted">未知组件类型</span>
  }
}

export const WIDGET_CATALOG = [
  { type: 'strength', label: '货币强弱' },
  { type: 'quotes', label: '报价表' },
  { type: 'correlation-heatmap', label: '相关性热力图' },
  { type: 'volatility', label: '波动率' },
  { type: 'dxy', label: 'DXY 美元指数' },
  { type: 'xau', label: '黄金 XAU' },
  { type: 'calendar', label: '宏观日历' },
]
