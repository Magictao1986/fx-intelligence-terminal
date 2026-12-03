import { DataWarnings } from '@/components/DataWarnings'
import { useMemo, useState } from 'react'
import { useCorrelation, useCandles } from '@/api/hooks'
import { boundaryError, boundaryStatus } from '@/lib/async'
import { Card } from '@/components/ui/Card'
import { AsyncBoundary } from '@/components/AsyncBoundary'
import { StatusBadge } from '@/components/StatusBadge'
import { Tabs } from '@/components/ui/Tabs'
import { Select } from '@/components/ui/Select'
import { EChart } from '@/components/charts/EChart'
import { chartPalette } from '@/lib/chartTheme'
import { MAJORS } from '@/lib/timeframes'
import { logReturns, rollingCorrelation } from '@/lib/indicators'

const WINDOW_PRESETS = [20, 50, 100, 200]

export default function Correlation() {
  const [selected, setSelected] = useState<string[]>(MAJORS)
  const [windowPreset, setWindowPreset] = useState<string>('100')
  const [customWindow, setCustomWindow] = useState(100)
  const [method, setMethod] = useState<'pearson' | 'spearman'>('pearson')
  const [symA, setSymA] = useState(MAJORS[0])
  const [symB, setSymB] = useState(MAJORS[1])

  const effectiveWindow = windowPreset === 'custom' ? customWindow : Number(windowPreset)
  const corr = useCorrelation(selected, effectiveWindow, method)
  const pal = chartPalette()

  const toggleSymbol = (sym: string) =>
    setSelected((prev) => {
      if (prev.includes(sym)) return prev.length > 2 ? prev.filter((s) => s !== sym) : prev
      return [...prev, sym]
    })

  const matrix = corr.data?.data?.matrix ?? []
  const heatData = matrix.flatMap((row, i) => row.map((v, j) => [j, i, v] as const))

  const heatOption = {
    grid: { left: 70, right: 24, top: 16, bottom: 86 },
    xAxis: { type: 'category' as const, data: selected, axisLabel: { color: pal.secondary, rotate: 45, fontSize: 10 } },
    yAxis: { type: 'category' as const, data: selected, axisLabel: { color: pal.secondary, fontSize: 10 } },
    visualMap: {
      min: -1,
      max: 1,
      calculable: true,
      orient: 'horizontal' as const,
      left: 'center',
      bottom: 0,
      itemWidth: 10,
      itemHeight: 90,
      precision: 2,
      textStyle: { color: pal.secondary },
      inRange: { color: [pal.down, pal.line, pal.up] },
    },
    series: [
      {
        type: 'heatmap' as const,
        data: heatData,
        label: { show: true, color: pal.text, fontSize: 10, formatter: (p: { value: [number, number, number] }) => p.value[2]?.toFixed(2) },
        itemStyle: { borderColor: pal.line, borderWidth: 1 },
      },
    ],
    tooltip: {
      formatter: (p: { value: [number, number, number] }) =>
        `${selected[p.value[1]]} × ${selected[p.value[0]]}<br/>相关系数: ${p.value[2]?.toFixed(3)}<br/>配对样本: ${corr.data?.data?.sample_size ?? '—'}`,
    },
  }

  // Rolling correlation between two chosen symbols on daily log returns.
  const cA = useCandles(symA, '1D')
  const cB = useCandles(symB, '1D')
  const roll = useMemo(() => {
    const a = cA.data?.data?.candles ?? []
    const b = cB.data?.data?.candles ?? []
    const mapB = new Map(b.map((c) => [c.t, c.c]))
    const pricesA: number[] = []
    const dates: string[] = []
    for (const ca of a) {
      const cb = mapB.get(ca.t)
      if (cb != null && ca.c > 0 && cb > 0) {
        pricesA.push(ca.c)
        dates.push(ca.t)
      }
    }
    const mapA = new Map(a.map((c) => [c.t, c.c]))
    const pricesB = b.filter((cb) => mapA.has(cb.t)).map((cb) => cb.c)
    if (pricesA.length < 5 || pricesB.length < 5) return { dates: [], values: [] as (number | null)[] }
    const ra = logReturns(pricesA)
    const rb = logReturns(pricesB)
    return { dates: dates.slice(1), values: rollingCorrelation(ra, rb, 60) }
  }, [cA.data, cB.data])

  const rollOption = {
    grid: { left: 50, right: 20, top: 24, bottom: 28 },
    xAxis: { type: 'category' as const, data: roll.dates, axisLabel: { color: pal.secondary, fontSize: 10 } },
    yAxis: { type: 'value' as const, min: -1, max: 1, axisLabel: { color: pal.secondary }, splitLine: { lineStyle: { color: pal.line } } },
    series: [
      {
        name: `${symA} / ${symB}`,
        type: 'line' as const,
        smooth: true,
        showSymbol: false,
        data: roll.values,
        lineStyle: { color: pal.accent },
        markLine: { data: [{ yAxis: 0 }], lineStyle: { color: pal.line } },
      },
    ],
    tooltip: { trigger: 'axis' as const },
  }

  return (
    <div className="flex flex-col gap-3">
      <DataWarnings warnings={corr.data?.meta.warnings} />
      <Card
        title="相关性矩阵"
        badge={<StatusBadge status={corr.data?.meta.status} provider={corr.data?.meta.provider} asOf={corr.data?.meta.generated_at} />}
        actions={
          <div className="flex items-center gap-2">
            <Tabs
              items={[
                ...WINDOW_PRESETS.map((w) => ({ key: String(w), label: `${w}` })),
                { key: 'custom', label: '自定义' },
              ]}
              active={windowPreset}
              onChange={setWindowPreset}
            />
            {windowPreset === 'custom' ? (
              <input
                type="number"
                min={10}
                max={500}
                value={customWindow}
                onChange={(e) => setCustomWindow(Number(e.target.value))}
                className="h-7 w-20 rounded-term border border-line bg-panelAlt px-2 text-xs mono"
                aria-label="自定义窗口"
              />
            ) : null}
            <Select
              value={method}
              onChange={(e) => setMethod(e.target.value as 'pearson' | 'spearman')}
              options={[
                { value: 'pearson', label: 'Pearson' },
                { value: 'spearman', label: 'Spearman' },
              ]}
            />
          </div>
        }
      >
        <div className="mb-2 flex flex-wrap gap-1.5">
          {MAJORS.map((sym) => (
            <button
              key={sym}
              onClick={() => toggleSymbol(sym)}
              aria-pressed={selected.includes(sym)}
              className={`h-6 rounded-term border px-2 text-xs mono ${selected.includes(sym) ? 'border-accent text-accent' : 'border-line text-inkMuted'}`}
            >
              {sym}
            </button>
          ))}
        </div>
        <AsyncBoundary status={boundaryStatus(corr, (d) => d.matrix.length === 0)} error={boundaryError(corr)}>
          <EChart option={heatOption} className="min-h-[320px]" />
          <p className="mt-1 text-[11px] text-inkMuted">
            窗口 {effectiveWindow} 期 · 样本量 {corr.data?.data?.sample_size ?? '—'} · {corr.data?.data?.note ?? ''}
          </p>
        </AsyncBoundary>
      </Card>

      <Card title="滚动相关性（60 期, 日 log returns）">
        <div className="mb-2 flex flex-wrap items-center gap-2">
          <Select value={symA} onChange={(e) => setSymA(e.target.value)} options={MAJORS.map((s) => ({ value: s, label: s }))} aria-label="品种 A" />
          <span className="text-inkMuted">×</span>
          <Select value={symB} onChange={(e) => setSymB(e.target.value)} options={MAJORS.map((s) => ({ value: s, label: s }))} aria-label="品种 B" />
        </div>
        <EChart option={rollOption} className="min-h-[260px]" />
      </Card>
    </div>
  )
}
