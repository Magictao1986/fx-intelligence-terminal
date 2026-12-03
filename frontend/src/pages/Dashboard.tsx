import { useHealth, useStrength, useQuote, useQuotes, useVolatility, useCorrelation, useMacroSeries, useProviders, useWatchlist } from '@/api/hooks'
import { boundaryError, boundaryStatus } from '@/lib/async'
import { Card } from '@/components/ui/Card'
import { AsyncBoundary } from '@/components/AsyncBoundary'
import { StatusBadge } from '@/components/StatusBadge'
import { QuoteTable } from '@/components/widgets/QuoteTable'
import { EChart } from '@/components/charts/EChart'
import { chartPalette } from '@/lib/chartTheme'
import { MAJORS } from '@/lib/timeframes'
import { formatPct, formatPrice, formatTimestamp } from '@/lib/format'
import type { EnvelopeMeta, Quote, StrengthCurrency, VolatilityRow } from '@/api/types'

function MetaBadge({ meta }: { meta?: EnvelopeMeta }) {
  if (!meta) return null
  return <StatusBadge status={meta.status} provider={meta.provider} asOf={meta.generated_at} />
}

function StrengthBoard({ meta, currencies }: { meta?: EnvelopeMeta; currencies: StrengthCurrency[] }) {
  const max = Math.max(...currencies.flatMap((c) => c.strength == null ? [] : [Math.abs(c.strength)]), 1e-9)
  const sorted = [...currencies].sort((a, b) => (a.rank ?? Infinity) - (b.rank ?? Infinity))
  return (
    <div className="flex flex-col gap-2">
      {sorted.map((c) => {
        const pct = ((Math.abs(c.strength ?? 0)) / max) * 100
        const up = c.strength != null && c.strength >= 0
        return (
          <div key={c.currency} className="flex items-center gap-2">
            <span className="mono w-8 text-xs text-ink2">{c.currency}</span>
            <div className="relative h-1.5 flex-1 overflow-hidden rounded-full bg-[#1a2738]">
              <div
                className={`h-full rounded-full ${up ? 'bg-up' : 'bg-down'}`}
                style={{ width: `${pct}%` }}
              />
            </div>
            <span className={`num w-16 text-right text-xs ${up ? 'text-up' : 'text-down'}`}>
              {c.strength == null ? '—' : `${c.strength >= 0 ? '+' : ''}${c.strength.toFixed(4)}`}
            </span>
            <span className="mono w-6 text-right text-[11px] text-inkMuted">#{c.rank}</span>
          </div>
        )
      })}
    </div>
  )
}

function AssetCard({ symbol, label }: { symbol: string; label: string }) {
  const q = useQuote(symbol)
  const unavailable = q.data?.data?.status === 'UNAVAILABLE' || q.data?.data?.price == null
  return (
    <Card
      title={label}
      badge={<StatusBadge status={q.data?.data?.status} provider={q.data?.data?.provider} asOf={q.data?.data?.received_timestamp} />}
      bodyClassName="justify-center"
    >
      <AsyncBoundary
        status={boundaryStatus(q)}
        error={boundaryError(q)}
        unavailableReason={`${label} 暂无真实数据源（缺少上游凭证或上游不可用），不展示 0 价或空图表。`}
      >
        {unavailable ? (
          <p className="py-4 text-center text-sm text-unavail">暂无真实数据源</p>
        ) : (
          <div className="flex items-baseline gap-3">
            <span className="num text-2xl text-ink">{formatPrice(q.data?.data?.price, symbol)}</span>
            <span className={`num text-sm ${(q.data?.data?.change_pct ?? 0) >= 0 ? 'text-up' : 'text-down'}`}>
              {formatPct(q.data?.data?.change_pct)}
            </span>
          </div>
        )}
      </AsyncBoundary>
    </Card>
  )
}

function VolatilitySummary({ rows }: { rows: VolatilityRow[] }) {
  const sorted = [...rows].sort((a, b) => b.atr_pct - a.atr_pct)
  const top = sorted.slice(0, 3)
  const bottom = sorted.slice(-3).reverse()
  const renderRow = (r: VolatilityRow) => (
    <div key={r.symbol} className="flex items-center gap-2 row-terminal">
      <span className="mono w-20 text-xs text-ink">{r.symbol}</span>
      <div className="h-3 flex-1 rounded-term bg-panelAlt">
        <div className="h-full rounded-term bg-warm" style={{ width: `${Math.min(r.atr_pct * 100, 100)}%` }} />
      </div>
      <span className="num w-16 text-right text-xs text-ink2">{r.atr_pct.toFixed(2)}%</span>
    </div>
  )
  return (
    <div className="flex flex-col gap-3">
      <div>
        <p className="mb-1 text-[11px] uppercase tracking-wide text-inkMuted">波动 Top 3</p>
        <div className="flex flex-col gap-1">{top.map(renderRow)}</div>
      </div>
      <div>
        <p className="mb-1 text-[11px] uppercase tracking-wide text-inkMuted">波动 Bottom 3</p>
        <div className="flex flex-col gap-1">{bottom.map(renderRow)}</div>
      </div>
    </div>
  )
}

function CorrelationThumb({ symbols }: { symbols: string[] }) {
  const corr = useCorrelation(symbols, 100, 'pearson')
  const pal = chartPalette()
  const flat = (corr.data?.data?.matrix ?? []).flat().filter((v): v is number => v != null)
  const absMax = Math.max(0.2, ...flat.map((v) => Math.abs(v)))
  const option = {
    visualMap: { min: -absMax, max: absMax, show: false, inRange: { color: [pal.down, '#16202e', pal.up] } },
    grid: { left: 60, right: 16, top: 24, bottom: 24 },
    xAxis: { type: 'category' as const, data: symbols, axisLabel: { color: pal.secondary, fontSize: 10 }, axisLine: { lineStyle: { color: pal.line } } },
    yAxis: { type: 'category' as const, data: symbols, axisLabel: { color: pal.secondary, fontSize: 10 }, axisLine: { lineStyle: { color: pal.line } } },
    series: [
      {
        type: 'heatmap' as const,
        data: (corr.data?.data?.matrix ?? []).flatMap((row, i) => row.map((v, j) => [j, i, v])),
        label: { show: true, color: pal.text, fontSize: 10, formatter: (p: { value: [number, number, number] }) => p.value[2]?.toFixed(2) },
        itemStyle: { borderColor: pal.line, borderWidth: 1 },
      },
    ],
    tooltip: { formatter: (p: { value: [number, number, number] }) => `${symbols[p.value[1]]} / ${symbols[p.value[0]]}: ${p.value[2]?.toFixed(3)}` },
  }
  return (
    <AsyncBoundary status={boundaryStatus(corr, (d) => d.matrix.length === 0)} error={boundaryError(corr)}>
      <EChart option={option} className="min-h-[200px]" />
    </AsyncBoundary>
  )
}

export default function Dashboard() {
  const health = useHealth()
  const strength = useStrength('1D')
  const quotes = useQuotes(MAJORS)
  const vol = useVolatility('1D', 20)
  const macro = useMacroSeries()
  const providers = useProviders()
  const watchlist = useWatchlist()
  const watchQuotes = useQuotes(watchlist.data?.data?.items?.map((i) => i.symbol) ?? [])

  const healthyCount = health.data?.data?.providers?.filter((p) => p.healthy).length ?? 0
  const providerTotal = health.data?.data?.providers?.length ?? 0

  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-12">
      {/* Status strip */}
      <Card className="md:col-span-2 xl:col-span-12" bodyClassName="!flex-row flex-wrap items-stretch gap-0 py-0">
        {[
          { label: 'DATA_MODE', value: health.data?.data?.mode ?? '—' },
          { label: 'GENERATED (UTC)', value: formatTimestamp(health.data?.data?.time_utc) },
          { label: 'PROVIDERS', value: `${healthyCount}/${providerTotal}` },
          { label: 'DATABASE', value: health.data?.data?.database ?? '—' },
        ].map((item, i) => (
          <div
            key={item.label}
            className={`flex min-w-[160px] flex-1 flex-col justify-center gap-1 px-4 py-3 ${i > 0 ? 'border-l border-line' : ''}`}
          >
            <p className="text-[9px] uppercase tracking-[0.16em] text-inkMuted">{item.label}</p>
            <p className="mono text-[15px] font-medium leading-none text-ink">{item.value}</p>
          </div>
        ))}
        {health.data?.meta.warnings.length ? (
          <p className="w-full border-t border-line px-4 py-2 text-[11px] text-warn">
            ⚠ {health.data.meta.warnings.join('；')}
          </p>
        ) : null}
      </Card>

      {/* Strength board */}
      <Card
        title="货币强弱榜（1D）"
        badge={<MetaBadge meta={strength.data?.meta} />}
        className="xl:col-span-7"
      >
        <AsyncBoundary status={boundaryStatus(strength, (d) => d.currencies.length === 0)} error={boundaryError(strength)}>
          <StrengthBoard meta={strength.data?.meta} currencies={strength.data?.data?.currencies ?? []} />
        </AsyncBoundary>
      </Card>

      {/* Cross-asset cards */}
      <div className="flex flex-col gap-3 xl:col-span-5">
        <AssetCard symbol="DXY" label="美元指数 DXY" />
        <AssetCard symbol="XAUUSD" label="黄金 XAU/USD" />
      </div>

      {/* Major quotes */}
      <Card title="主要货币对报价" badge={<MetaBadge meta={quotes.data?.meta} />} className="xl:col-span-7">
        <AsyncBoundary status={boundaryStatus(quotes, (d) => d.length === 0)} error={boundaryError(quotes)}>
          <QuoteTable quotes={quotes.data?.data ?? []} />
        </AsyncBoundary>
      </Card>

      {/* Volatility summary */}
      <Card title="波动率概览（ATR%）" badge={<MetaBadge meta={vol.data?.meta} />} className="xl:col-span-5">
        <AsyncBoundary status={boundaryStatus(vol, (d) => d.length === 0)} error={boundaryError(vol)}>
          <VolatilitySummary rows={vol.data?.data ?? []} />
        </AsyncBoundary>
      </Card>

      {/* Correlation thumbnail */}
      <Card title="相关性摘要（3×3, 100 期, Pearson）" className="self-start xl:col-span-6">
        <CorrelationThumb symbols={MAJORS.slice(0, 3)} />
      </Card>

      {/* Macro latest */}
      <Card title="宏观数据最新值" badge={<MetaBadge meta={macro.data?.meta} />} className="xl:col-span-6">
        <AsyncBoundary status={boundaryStatus(macro, (d) => d.length === 0)} error={boundaryError(macro)}>
          <div className="flex flex-col gap-1.5">
            {(macro.data?.data ?? []).slice(0, 6).map((s) => (
              <div key={s.series_id} className="flex items-center gap-2 row-terminal text-xs">
                <span className="min-w-0 flex-1 truncate text-ink2">{s.name}</span>
                <span className="mono text-inkMuted">{s.last_observation_date ?? '—'}</span>
                <StatusBadge status={s.status} />
              </div>
            ))}
          </div>
        </AsyncBoundary>
      </Card>

      {/* Provider lights */}
      <Card title="数据源状态" badge={<MetaBadge meta={providers.data?.meta} />} className="xl:col-span-6">
        <AsyncBoundary status={boundaryStatus(providers, (d) => d.length === 0)} error={boundaryError(providers)}>
          <div className="flex flex-col gap-1.5">
            {(providers.data?.data ?? []).map((p) => (
              <div key={p.name} className="flex items-center gap-2 row-terminal text-xs">
                <span
                  className={`inline-block h-2 w-2 rounded-full ${p.healthy ? 'bg-up' : 'bg-down'}`}
                  role="img"
                  aria-label={p.healthy ? '健康' : '异常'}
                />
                <span className="min-w-0 flex-1 truncate text-ink2">{p.display_name || p.name}</span>
                <span className="mono text-inkMuted">{p.data_status}</span>
              </div>
            ))}
          </div>
        </AsyncBoundary>
      </Card>

      {/* Watchlist snapshot */}
      <Card title="关注列表快照" className="md:col-span-2 xl:col-span-6">
        <AsyncBoundary
          status={boundaryStatus(watchlist, (d) => d.items.length === 0)}
          error={boundaryError(watchlist)}
          emptyMessage="关注列表为空"
        >
          <QuoteTable quotes={watchQuotes.data?.data ?? []} />
        </AsyncBoundary>
      </Card>
    </div>
  )
}
