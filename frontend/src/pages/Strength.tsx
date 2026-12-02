import { useMemo, useState } from 'react'
import { useStrength } from '@/api/hooks'
import { useCapabilityStore } from '@/store/capabilities'
import { boundaryError, boundaryStatus } from '@/lib/async'
import { Card } from '@/components/ui/Card'
import { AsyncBoundary } from '@/components/AsyncBoundary'
import { StatusBadge } from '@/components/StatusBadge'
import { Tabs } from '@/components/ui/Tabs'
import { DataTable } from '@/components/ui/DataTable'
import { EChart } from '@/components/charts/EChart'
import { chartPalette } from '@/lib/chartTheme'
import { STRENGTH_CURRENCIES, STRENGTH_TIMEFRAMES } from '@/lib/timeframes'
import type { StrengthCurrency, StrengthResult } from '@/api/types'

function useStrengthMatrix(): Record<string, StrengthCurrency[]> {
  // Cross-period comparison used to fire 7 heavy requests at once, which
  // saturated the browser connection pool on a free feed and left the page
  // blank. Only the two cheap reference periods are prefetched; other periods
  // load when the user actually selects that tab.
  const daily = useStrength('1D')
  const weekly = useStrength('1W')
  return useMemo(
    () => ({ '1D': daily.data?.data?.currencies ?? [], '1W': weekly.data?.data?.currencies ?? [] }),
    [daily.data, weekly.data],
  )
}

export default function Strength() {
  const [activeTf, setActiveTf] = useState<string>('1D')
  const [selected, setSelected] = useState<string[]>(STRENGTH_CURRENCIES)
  const cap = useCapabilityStore()
  const query = useStrength(activeTf)
  const matrix = useStrengthMatrix()
  const pal = chartPalette()
  const matrixTfs = Object.keys(matrix)

  const insufficient = (query.error as { code?: string } | null)?.code === 'INSUFFICIENT_DATA'
  const status = insufficient ? 'unavailable' : boundaryStatus(query, (d: StrengthResult) => d.currencies.length === 0)

  const supported = (tf: string) => cap.isSupported('EURUSD', tf)
  const currencies = query.data?.data?.currencies ?? []
  const sorted = [...currencies].sort((a, b) => a.rank - b.rank)

  const toggleCurrency = (cur: string) =>
    setSelected((prev) => (prev.includes(cur) ? prev.filter((c) => c !== cur) : [...prev, cur]))

  const barOption = {
    grid: { left: 50, right: 24, top: 8, bottom: 24 },
    xAxis: { type: 'value' as const, axisLabel: { color: pal.secondary }, splitLine: { lineStyle: { color: pal.line } } },
    yAxis: { type: 'category' as const, data: sorted.map((c) => c.currency).reverse(), axisLabel: { color: pal.secondary } },
    series: [
      {
        type: 'bar' as const,
        data: sorted
          .map((c) => ({
            value: c.strength ?? 0,
            itemStyle: { color: c.strength == null ? pal.unavailable : c.strength >= 0 ? pal.up : pal.down },
          }))
          .reverse(),
        barWidth: 12,
      },
    ],
    tooltip: { trigger: 'axis' as const },
  }

  const lineOption = {
    grid: { left: 50, right: 20, top: 24, bottom: 28 },
    legend: { textStyle: { color: pal.secondary }, top: 0, type: 'scroll' as const },
    xAxis: { type: 'category' as const, data: matrixTfs, axisLabel: { color: pal.secondary } },
    yAxis: { type: 'value' as const, axisLabel: { color: pal.secondary }, splitLine: { lineStyle: { color: pal.line } } },
    series: selected.map((cur) => ({
      name: cur,
      type: 'line' as const,
      smooth: true,
      data: matrixTfs.map((tf) => matrix[tf]?.find((c) => c.currency === cur)?.strength ?? null),
    })),
    tooltip: { trigger: 'axis' as const },
  }

  const heatData = STRENGTH_CURRENCIES.flatMap((cur, ci) =>
    matrixTfs.map((tf, ti) => [ti, ci, matrix[tf]?.find((c) => c.currency === cur)?.strength ?? null] as const),
  )
  const heatAbs = Math.max(1e-4, ...heatData.map((d) => Math.abs(d[2] ?? 0)))
  const heatOption = {
    grid: { left: 60, right: 20, top: 16, bottom: 28 },
    xAxis: { type: 'category' as const, data: matrixTfs, axisLabel: { color: pal.secondary } },
    yAxis: { type: 'category' as const, data: STRENGTH_CURRENCIES, axisLabel: { color: pal.secondary } },
    visualMap: { min: -heatAbs, max: heatAbs, show: false, inRange: { color: [pal.down, '#16202e', pal.up] } },
    series: [
      {
        type: 'heatmap' as const,
        data: heatData,
        label: { show: true, color: pal.text, fontSize: 10, formatter: (p: { value: [number, number, number | null] }) => (p.value[2] == null ? '—' : p.value[2].toFixed(4).replace('-0.0000', '0.0000')) },
        itemStyle: { borderColor: pal.line, borderWidth: 1 },
      },
    ],
    tooltip: { formatter: (p: { value: [number, number, number | null] }) => `${STRENGTH_CURRENCIES[p.value[1]]} / ${matrixTfs[p.value[0]] ?? '—'}: ${p.value[2] == null ? '—' : p.value[2].toFixed(4)}` },
  }

  const columns = [
    { key: 'rank', title: '排名', align: 'right' as const, render: (r: StrengthCurrency) => <span className="mono text-inkMuted">#{r.rank}</span> },
    { key: 'currency', title: '货币', render: (r: StrengthCurrency) => <span className="mono text-ink">{r.currency}</span> },
    {
      key: 'strength',
      title: '强弱值',
      align: 'right' as const,
      render: (r: StrengthCurrency) =>
        r.strength == null ? (
          <span className="num text-inkMuted">—</span>
        ) : (
          <span className={`num ${r.strength >= 0 ? 'text-up' : 'text-down'}`}>
            {r.strength >= 0 ? '+' : ''}{r.strength.toFixed(4)}
          </span>
        ),
    },
    {
      key: 'change',
      title: '变化',
      align: 'right' as const,
      render: (r: StrengthCurrency) =>
        r.change == null ? (
          <span className="num text-inkMuted">—</span>
        ) : (
          <span className={`num ${r.change >= 0 ? 'text-up' : 'text-down'}`}>{r.change >= 0 ? '+' : ''}{r.change.toFixed(4)}</span>
        ),
    },
    { key: 'confidence', title: '置信度', align: 'right' as const, render: (r: StrengthCurrency) => <span className="num text-ink2">{r.confidence == null ? '—' : `${(r.confidence * 100).toFixed(0)}%`}</span> },
    { key: 'sample_size', title: '样本', align: 'right' as const, render: (r: StrengthCurrency) => <span className="num text-ink2">{r.sample_size}</span> },
    { key: 'quality', title: '质量', render: (r: StrengthCurrency) => <span className="text-ink2">{r.quality}</span> },
  ]

  return (
    <div className="flex flex-col gap-3">
      <Card
        title="货币强弱"
        badge={<StatusBadge status={query.data?.meta.status} provider={query.data?.meta.provider} asOf={query.data?.meta.generated_at} />}
        actions={
          <Tabs
            items={STRENGTH_TIMEFRAMES.map((tf) => ({
              key: tf,
              label: tf,
              disabled: !supported(tf),
              tip: supported(tf) ? undefined : '该数据源不支持此周期',
            }))}
            active={activeTf}
            onChange={setActiveTf}
          />
        }
      >
        <AsyncBoundary
          status={status}
          error={boundaryError(query)}
          unavailableReason={
            insufficient
              ? '该周期上游 K 线不足（Twelve Data 免费档限流或历史长度不够），不是行情伪造，换 1D / 1W 或稍后再试。'
              : undefined
          }
        >
          <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
            <DataTable columns={columns} rows={sorted} rowKey={(r) => r.currency} />
            <EChart option={barOption} className="min-h-[260px]" />
          </div>
        </AsyncBoundary>
      </Card>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <Card title="强弱曲线（跨周期快照）">
          <div className="mb-2 flex flex-wrap gap-1.5">
            {STRENGTH_CURRENCIES.map((cur) => (
              <button
                key={cur}
                onClick={() => toggleCurrency(cur)}
                aria-pressed={selected.includes(cur)}
                className={`h-6 rounded-term border px-2 text-xs mono ${selected.includes(cur) ? 'border-accent text-accent' : 'border-line text-inkMuted'}`}
              >
                {cur}
              </button>
            ))}
          </div>
          <EChart option={lineOption} className="min-h-[260px]" />
        </Card>
        <Card title="强弱热力图（周期 × 货币）">
          <EChart option={heatOption} className="min-h-[260px]" />
        </Card>
      </div>

      <Card title="关于强弱口径" bodyClassName="gap-1">
        <p className="text-xs text-ink2">
          本页强弱基于 28 个货币对的对数收益回归（WLS log-return，约束 sum(S)=0），是对一篮子货币的相对强弱评估，
          <strong>不是 DXY 美元指数</strong>。DXY 仅为 6 种货币的加权几何平均，口径与本模型不同，不可直接互换。
        </p>
      </Card>
    </div>
  )
}
