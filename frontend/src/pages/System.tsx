import { useInstruments, useProviders } from '@/api/hooks'
import { boundaryError, boundaryStatus } from '@/lib/async'
import { Card } from '@/components/ui/Card'
import { AsyncBoundary } from '@/components/AsyncBoundary'
import { StatusBadge } from '@/components/StatusBadge'
import { DataTable } from '@/components/ui/DataTable'
import { ALL_TIMEFRAMES } from '@/lib/timeframes'
import type { ProviderStatus } from '@/api/types'

export default function System() {
  const providers = useProviders()
  const instruments = useInstruments()

  const providerColumns = [
    {
      key: 'name',
      title: 'Provider',
      render: (p: ProviderStatus) => (
        <div>
          <p className="mono text-ink">{p.name}</p>
          <p className="text-[11px] text-inkMuted">{p.display_name}</p>
        </div>
      ),
    },
    {
      key: 'enabled',
      title: '启用',
      render: (p: ProviderStatus) => <span className={p.enabled ? 'text-up' : 'text-inkMuted'}>{p.enabled ? '是' : '否'}</span>,
    },
    {
      key: 'healthy',
      title: '健康',
      render: (p: ProviderStatus) => (
        <span className="flex items-center gap-1.5">
          <span className={`inline-block h-2 w-2 rounded-full ${p.healthy ? 'bg-up' : 'bg-down'}`} />
          <span className="text-ink2">{p.healthy ? '正常' : '异常'}</span>
        </span>
      ),
    },
    { key: 'data_status', title: '数据状态', render: (p: ProviderStatus) => <StatusBadge status={p.data_status} /> },
    {
      key: 'requires_api_key',
      title: '需要 Key',
      render: (p: ProviderStatus) => <span className="text-ink2">{p.requires_api_key ? '是' : '否'}</span>,
    },
    {
      key: 'capabilities',
      title: '能力',
      render: (p: ProviderStatus) => (
        <div className="flex flex-col gap-0.5 text-[11px] text-ink2">
          <span className="mono">周期: {p.capabilities.timeframes.join(', ') || '—'}</span>
          <span>实时: {p.capabilities.realtime ? '是' : '否'} · 成交量: {p.capabilities.volume ? '是' : '否'}</span>
        </div>
      ),
    },
    {
      key: 'limitations',
      title: '限制',
      render: (p: ProviderStatus) => <span className="text-[11px] text-ink2">{p.limitations.join('；') || '—'}</span>,
    },
    {
      key: 'last_error',
      title: '最近错误',
      render: (p: ProviderStatus) => <span className="text-[11px] text-down">{p.last_error ?? '—'}</span>,
    },
  ]

  const caps = instruments.data?.meta.capabilities ?? {}
  const capSymbols = Object.keys(caps)

  return (
    <div className="flex flex-col gap-3">
      <Card title="DATA_MODE 运行模式" bodyClassName="gap-2">
        <table className="w-full text-xs">
          <thead>
            <tr className="border-b border-line text-inkMuted">
              <th scope="col" className="px-2 py-1.5 text-left">模式</th>
              <th scope="col" className="px-2 py-1.5 text-left">DATA_MODE</th>
              <th scope="col" className="px-2 py-1.5 text-left">使用 Provider</th>
              <th scope="col" className="px-2 py-1.5 text-left">UI 表现</th>
            </tr>
          </thead>
          <tbody>
            <tr className="border-b border-line/60">
              <td className="px-2 py-1.5 text-ink">Demo（默认）</td>
              <td className="mono px-2 py-1.5 text-ink2">demo</td>
              <td className="px-2 py-1.5 text-ink2">DemoProvider only</td>
              <td className="px-2 py-1.5 text-ink2">顶部红色 SIMULATED DATA 横幅</td>
            </tr>
            <tr className="border-b border-line/60">
              <td className="px-2 py-1.5 text-ink">Live-public</td>
              <td className="mono px-2 py-1.5 text-ink2">live</td>
              <td className="px-2 py-1.5 text-ink2">Frankfurter（REFERENCE）、CFTC（可达时）</td>
              <td className="px-2 py-1.5 text-ink2">按组件显示状态徽章；无授权数据源的品种显示 UNAVAILABLE（DXY 免费档不可得，XAUUSD 需 TWELVE_DATA_API_KEY）</td>
            </tr>
            <tr>
              <td className="px-2 py-1.5 text-ink">Live-keyed</td>
              <td className="mono px-2 py-1.5 text-ink2">live + keys</td>
              <td className="px-2 py-1.5 text-ink2">+ TwelveData / FRED</td>
              <td className="px-2 py-1.5 text-ink2">徽章升级为 DELAYED / EOD</td>
            </tr>
          </tbody>
        </table>
      </Card>

      <Card
        title="Provider 状态"
        badge={<StatusBadge status={providers.data?.meta.status} provider={providers.data?.meta.provider} />}
      >
        <AsyncBoundary status={boundaryStatus(providers, (d) => d.length === 0)} error={boundaryError(providers)}>
          <DataTable columns={providerColumns} rows={providers.data?.data ?? []} rowKey={(p) => p.name} />
        </AsyncBoundary>
      </Card>

      <Card title="周期能力矩阵" badge={<StatusBadge status={instruments.data?.meta.status} provider={instruments.data?.meta.provider} />}>
        <AsyncBoundary status={boundaryStatus(instruments, () => capSymbols.length === 0)} error={boundaryError(instruments)}>
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-line bg-panelAlt">
                  <th scope="col" className="px-2 py-1.5 text-left text-inkMuted">品种</th>
                  {ALL_TIMEFRAMES.map((tf) => (
                    <th key={tf} scope="col" className="px-2 py-1.5 text-center text-inkMuted mono">{tf}</th>
                  ))}
                  <th scope="col" className="px-2 py-1.5 text-left text-inkMuted">状态</th>
                </tr>
              </thead>
              <tbody>
                {capSymbols.map((sym) => {
                  const entry = caps[sym]
                  return (
                    <tr key={sym} className="border-b border-line/60 row-terminal">
                      <td className="mono px-2 text-ink">{sym}</td>
                      {ALL_TIMEFRAMES.map((tf) => (
                        <td key={tf} className="px-2 text-center">
                          {entry.timeframes.includes(tf) ? (
                            <span className="text-up" aria-label={`支持 ${tf}`}>✓</span>
                          ) : (
                            <span className="text-inkMuted" aria-label={`不支持 ${tf}`}>—</span>
                          )}
                        </td>
                      ))}
                      <td className="px-2"><StatusBadge status={entry.status} /></td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </AsyncBoundary>
      </Card>
    </div>
  )
}
