import { useState } from 'react'
import { useCot, useMacroObservations, useMacroSeries } from '@/api/hooks'
import { boundaryError, boundaryStatus } from '@/lib/async'
import { Card } from '@/components/ui/Card'
import { AsyncBoundary } from '@/components/AsyncBoundary'
import { StatusBadge } from '@/components/StatusBadge'
import { DataTable } from '@/components/ui/DataTable'
import { EChart } from '@/components/charts/EChart'
import { chartPalette } from '@/lib/chartTheme'
import type { CotItem, MacroSeries } from '@/api/types'

function CountryRate({ series, code }: { series: MacroSeries | undefined; code: string }) {
  const enabled = !!series && series.status !== 'UNAVAILABLE'
  const obs = useMacroObservations(series?.series_id ?? '', enabled)
  const last = obs.data?.data?.observations?.slice(-1)[0]
  return (
    <div className="rounded-term border border-[color:var(--border-subtle)] bg-[#0b1420] px-3 py-2.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium text-ink2">{code}</span>
        {series ? <StatusBadge status={series.status} /> : null}
      </div>
      <div className="num mt-1.5 text-[22px] leading-none text-ink">{last ? last.value.toFixed(2) : '—'}</div>
      <div className="mt-1.5 truncate text-[10px] text-inkMuted">{series ? series.name : '无对应序列'}</div>
    </div>
  )
}

export default function Macro() {
  const macro = useMacroSeries()
  const cot = useCot()
  const [selectedId, setSelectedId] = useState<string>('')
  const selected = macro.data?.data?.find((s) => s.series_id === selectedId) ?? macro.data?.data[0]
  const obs = useMacroObservations(selected?.series_id ?? '', !!selected && selected.status !== 'UNAVAILABLE')
  const pal = chartPalette()

  const observations = obs.data?.data?.observations ?? []
  const lineOption = {
    grid: { left: 50, right: 20, top: 16, bottom: 28 },
    xAxis: { type: 'category' as const, data: observations.map((o) => o.date), axisLabel: { color: pal.secondary, fontSize: 10 } },
    yAxis: { type: 'value' as const, scale: true, axisLabel: { color: pal.secondary }, splitLine: { lineStyle: { color: pal.line } } },
    series: [
      {
        name: selected?.name ?? '',
        type: 'line' as const,
        smooth: true,
        showSymbol: false,
        data: observations.map((o) => o.value),
        lineStyle: { color: pal.accent },
        areaStyle: { color: pal.accent, opacity: 0.1 },
        symbolSize: 4,
      },
    ],
    tooltip: {
      trigger: 'axis' as const,
      formatter: (ps: { dataIndex: number }[]) => {
        const o = observations[ps[0].dataIndex]
        if (!o) return ''
        return `观测期: ${o.date}<br/>发布日: ${o.release_date ?? '—'}${o.is_revised ? '<br/>（已修订）' : ''}<br/>值: ${o.value}`
      },
    },
  }

  const rateSeries = macro.data?.data?.filter((s) => /Federal Funds|Deposit Facility|Policy Rate|政策利率/i.test(s.name)) ?? []
  const byCountry = (cc: string) => rateSeries.find((s) => s.country === cc)

  const cotColumns = [
    { key: 'currency', title: '货币', render: (r: CotItem) => <span className="mono text-ink">{r.currency}</span> },
    { key: 'cl', title: '商业多', align: 'right' as const, render: (r: CotItem) => <span className="num">{r.commercial_long}</span> },
    { key: 'cs', title: '商业空', align: 'right' as const, render: (r: CotItem) => <span className="num">{r.commercial_short}</span> },
    { key: 'cn', title: '商业净', align: 'right' as const, render: (r: CotItem) => <span className={`num ${r.commercial_net >= 0 ? 'text-up' : 'text-down'}`}>{r.commercial_net}</span> },
    { key: 'nl', title: '非商业多', align: 'right' as const, render: (r: CotItem) => <span className="num">{r.noncommercial_long}</span> },
    { key: 'ns', title: '非商业空', align: 'right' as const, render: (r: CotItem) => <span className="num">{r.noncommercial_short}</span> },
    { key: 'nn', title: '非商业净', align: 'right' as const, render: (r: CotItem) => <span className={`num ${r.noncommercial_net >= 0 ? 'text-up' : 'text-down'}`}>{r.noncommercial_net}</span> },
    { key: 'rl', title: '非报告多', align: 'right' as const, render: (r: CotItem) => <span className="num">{r.nonreportable_long}</span> },
    { key: 'rs', title: '非报告空', align: 'right' as const, render: (r: CotItem) => <span className="num">{r.nonreportable_short}</span> },
    { key: 'chg', title: '周净变化', align: 'right' as const, render: (r: CotItem) => <span className={`num ${r.net_change_wow >= 0 ? 'text-up' : 'text-down'}`}>{r.net_change_wow}</span> },
    { key: 'pct', title: '历史百分位', align: 'right' as const, render: (r: CotItem) => <span className="num text-ink2">{r.net_percentile == null ? '—' : `${r.net_percentile.toFixed(0)}%`}</span> },
  ]

  return (
    <div className="grid grid-cols-1 gap-3 xl:grid-cols-12">
      {/* Series list */}
      <Card title="宏观序列" badge={<StatusBadge status={macro.data?.meta.status} provider={macro.data?.meta.provider} />} className="xl:col-span-5">
        <AsyncBoundary status={boundaryStatus(macro, (d) => d.length === 0)} error={boundaryError(macro)}>
          <div className="flex flex-col gap-1">
            {(macro.data?.data ?? []).map((s) => (
              <button
                key={s.series_id}
                onClick={() => setSelectedId(s.series_id)}
                aria-pressed={selected?.series_id === s.series_id}
                className={`flex items-center gap-2 rounded-term border px-2 py-1.5 text-left text-xs ${selected?.series_id === s.series_id ? 'border-accent bg-accent/10' : 'border-line hover:bg-panelAlt'}`}
              >
                <span className="min-w-0 flex-1 truncate text-ink2">{s.name}</span>
                <span className="mono text-inkMuted">{s.country} · {s.frequency}</span>
                <StatusBadge status={s.status} />
              </button>
            ))}
          </div>
        </AsyncBoundary>
      </Card>

      {/* Selected series chart */}
      <Card
        title={selected?.name ?? '序列图表'}
        badge={selected ? <StatusBadge status={selected.status} provider={selected.source} /> : undefined}
        className="xl:col-span-7"
      >
        <AsyncBoundary
          status={selected?.status === 'UNAVAILABLE' ? 'unavailable' : boundaryStatus(obs, (d) => d.observations.length === 0)}
          error={boundaryError(obs)}
          unavailableReason={selected?.note ?? '该宏观序列缺少配置凭证，暂无观测值。'}
        >
          <EChart option={lineOption} className="min-h-[260px]" />
          <p className="mt-1 text-[11px] text-inkMuted">
            注：观测期（observation date）是数据所属时段；发布日（release date）是官方公布日期，二者为独立字段，不可混淆。
          </p>
        </AsyncBoundary>
      </Card>

      {/* Country comparison */}
      <Card title="主要国家利率对比" className="self-start xl:col-span-5">
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <CountryRate code="US" series={byCountry('US')} />
          <CountryRate code="EU" series={byCountry('EA')} />
          <CountryRate code="UK" series={byCountry('GB')} />
          <CountryRate code="JP" series={byCountry('JP')} />
        </div>
        <p className="mt-2 text-[10px] text-inkMuted">各央行政策利率最新观测值，单位 %，口径见「宏观序列」中的 FRED 序列名。</p>
      </Card>

      {/* COT */}
      <Card
        title="COT 持仓报告"
        badge={
          <StatusBadge
            status={cot.data?.data?.status}
            provider={cot.data?.data?.source}
            asOf={cot.data?.data?.release_date}
          />
        }
        className="xl:col-span-7"
      >
        <AsyncBoundary status={boundaryStatus(cot, (d) => d.items.length === 0)} error={boundaryError(cot)}>
          <p className="mb-2 text-[11px] text-inkMuted">
            报告日: <span className="mono">{cot.data?.data?.report_date ?? '—'}</span> · 发布日:{' '}
            <span className="mono">{cot.data?.data?.release_date ?? '—'}</span> · 来源: {cot.data?.data?.source ?? '—'}
          </p>
          <DataTable columns={cotColumns} rows={cot.data?.data?.items ?? []} rowKey={(r) => r.currency} />
        </AsyncBoundary>
      </Card>
    </div>
  )
}
