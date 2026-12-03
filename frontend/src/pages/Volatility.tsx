import { DataWarnings } from '@/components/DataWarnings'
import { useState } from 'react'
import { useQueries } from '@tanstack/react-query'
import { useVolatility } from '@/api/hooks'
import { api } from '@/api/client'
import { useCapabilityStore } from '@/store/capabilities'
import { boundaryError, boundaryStatus } from '@/lib/async'
import { Card } from '@/components/ui/Card'
import { AsyncBoundary } from '@/components/AsyncBoundary'
import { StatusBadge } from '@/components/StatusBadge'
import { DataTable } from '@/components/ui/DataTable'
import { Tabs } from '@/components/ui/Tabs'
import { EChart } from '@/components/charts/EChart'
import { chartPalette } from '@/lib/chartTheme'
import { STRENGTH_TIMEFRAMES } from '@/lib/timeframes'
import type { VolatilityRow } from '@/api/types'

export default function Volatility() {
  const [timeframe, setTimeframe] = useState('1D')
  const [window, setWindow] = useState(20)
  const cap = useCapabilityStore()
  const query = useVolatility(timeframe, window)
  const pal = chartPalette()
  const rows = query.data?.data ?? []
  const sorted = [...rows].sort((a, b) => b.atr_pct - a.atr_pct)

  const barOption = {
    grid: { left: 70, right: 24, top: 8, bottom: 24 },
    xAxis: { type: 'value' as const, axisLabel: { color: pal.secondary }, splitLine: { lineStyle: { color: pal.line } } },
    yAxis: { type: 'category' as const, data: sorted.map((r) => r.symbol).reverse(), axisLabel: { color: pal.secondary, fontSize: 10 } },
    series: [
      {
        type: 'bar' as const,
        data: sorted.map((r) => ({ value: r.atr_pct, itemStyle: { color: pal.warn } })).reverse(),
        barWidth: 10,
      },
    ],
    tooltip: { trigger: 'axis' as const },
  }

  // HV percentile heatmap: symbol × timeframe (available snapshots).
  const tfList = STRENGTH_TIMEFRAMES.filter((tf) => cap.isSupported('EURUSD', tf))
  // useQueries keeps the hook count constant when capabilities change.
  const heatQueries = useQueries({
    queries: [{
      queryKey: ['volatility', 'heatmap', window, tfList.join(',')],
      queryFn: async () => {
        const entries = await Promise.all(tfList.map(async (tf) => [tf, (await api.get<VolatilityRow[]>('/api/v1/volatility', { timeframe: tf, window }, 260_000)).data] as const))
        return new Map(entries)
      },
      staleTime: 60_000,
      enabled: tfList.length > 0,
    }],
  })
  const heatRows = heatQueries[0]?.data ?? new Map<string, VolatilityRow[]>()
  const heatData = rows.flatMap((r, ri) =>
    tfList.map((tf, ti) => {
      const qRow = heatRows.get(tf)?.find((x) => x.symbol === r.symbol)
      return [ti, ri, qRow?.hv_percentile ?? null] as const
    }),
  )
  const heatOption = {
    grid: { left: 70, right: 20, top: 16, bottom: 28 },
    xAxis: { type: 'category' as const, data: tfList, axisLabel: { color: pal.secondary } },
    yAxis: { type: 'category' as const, data: rows.map((r) => r.symbol), axisLabel: { color: pal.secondary, fontSize: 10 } },
    visualMap: { min: 0, max: 100, show: false, inRange: { color: [pal.up, pal.line, pal.down] } },
    series: [
      {
        type: 'heatmap' as const,
        data: heatData,
        label: { show: true, color: pal.text, fontSize: 10, formatter: (p: { value: [number, number, number | null] }) => (p.value[2] == null ? '—' : p.value[2].toFixed(0)) },
        itemStyle: { borderColor: pal.line, borderWidth: 1 },
      },
    ],
  }

  const columns = [
    { key: 'symbol', title: '品种', render: (r: VolatilityRow) => <span className="mono text-ink">{r.symbol}</span> },
    { key: 'atr', title: 'ATR', align: 'right' as const, render: (r: VolatilityRow) => <span className="num text-ink2">{r.atr.toFixed(5)}</span> },
    { key: 'atr_pct', title: 'ATR%', align: 'right' as const, render: (r: VolatilityRow) => <span className="num text-ink">{r.atr_pct.toFixed(2)}%</span> },
    { key: 'hv_annualized', title: 'HV 年化', align: 'right' as const, render: (r: VolatilityRow) => <span className="num text-ink2">{(r.hv_annualized * 100).toFixed(1)}%</span> },
    { key: 'hv_percentile', title: '百分位', align: 'right' as const, render: (r: VolatilityRow) => <span className="num text-ink2">{r.hv_percentile == null ? '—' : `${r.hv_percentile.toFixed(0)}%`}</span> },
    { key: 'rank', title: 'HV Rank', align: 'right' as const, render: (r: VolatilityRow) => <span className="mono text-inkMuted">#{r.rank}</span> },
    {
      key: 'change',
      title: '变化',
      align: 'right' as const,
      render: (r: VolatilityRow) => (
        <span className={`num ${r.change >= 0 ? 'text-up' : 'text-down'}`}>{r.change >= 0 ? '+' : ''}{r.change.toFixed(5)}</span>
      ),
    },
    { key: 'sample_size', title: '样本', align: 'right' as const, render: (r: VolatilityRow) => <span className="num text-inkMuted">{r.sample_size}</span> },
  ]

  return (
    <div className="flex flex-col gap-3">
      <DataWarnings warnings={query.data?.meta.warnings} />
      <Card
        title="波动率排名"
        badge={<StatusBadge status={query.data?.meta.status} provider={query.data?.meta.provider} asOf={query.data?.meta.generated_at} />}
        actions={
          <div className="flex items-center gap-2">
            <Tabs
              items={STRENGTH_TIMEFRAMES.map((tf) => ({
                key: tf,
                label: tf,
                disabled: !cap.isSupported('EURUSD', tf),
                tip: cap.isSupported('EURUSD', tf) ? undefined : '该数据源不支持此周期',
              }))}
              active={timeframe}
              onChange={setTimeframe}
            />
            <SelectWindow value={window} onChange={setWindow} />
          </div>
        }
      >
        <AsyncBoundary status={boundaryStatus(query, (d) => d.length === 0)} error={boundaryError(query)}>
          <DataTable columns={columns} rows={sorted} rowKey={(r) => r.symbol} />
        </AsyncBoundary>
      </Card>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <Card title="ATR% 横向对比">
          <AsyncBoundary status={boundaryStatus(query, (d) => d.length === 0)} error={boundaryError(query)}>
            <EChart option={barOption} className="min-h-[280px]" />
          </AsyncBoundary>
        </Card>
        <Card title="HV 百分位热力图（品种 × 周期）">
          <EChart option={heatOption} className="min-h-[280px]" />
        </Card>
      </div>
    </div>
  )
}

function SelectWindow({ value, onChange }: { value: number; onChange: (v: number) => void }) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(Number(e.target.value))}
      className="h-7 rounded-term border border-line bg-panelAlt px-2 text-xs mono"
      aria-label="滚动窗口"
    >
      {[10, 20, 50, 100].map((w) => (
        <option key={w} value={w}>{w} 期</option>
      ))}
    </select>
  )
}
