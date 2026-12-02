import { useLocation } from 'react-router-dom'
import { useThemeStore } from '@/store/theme'
import { useHealth } from '@/api/hooks'
import { formatTimestamp } from '@/lib/format'

const TITLES: Record<string, { eyebrow: string; title: string }> = {
  '/': { eyebrow: 'MARKET OVERVIEW', title: '行情总览' },
  '/strength': { eyebrow: 'CURRENCY STRENGTH', title: '货币强弱' },
  '/charts': { eyebrow: 'PRICE ACTION', title: 'K 线图表' },
  '/correlation': { eyebrow: 'CROSS ASSET', title: '相关性矩阵' },
  '/volatility': { eyebrow: 'RISK', title: '波动率' },
  '/macro': { eyebrow: 'MACRO & COT', title: '宏观 + 持仓报告' },
  '/watchlist': { eyebrow: 'WATCHLIST', title: '关注列表' },
  '/workspace': { eyebrow: 'WORKSPACE', title: '工作区' },
  '/system': { eyebrow: 'SYSTEM', title: '系统状态' },
}

export function TopBar() {
  const { mode, setMode } = useThemeStore()
  const health = useHealth()
  const { pathname } = useLocation()
  const meta = TITLES[pathname] ?? TITLES['/']
  const healthy = health.data?.data?.providers?.filter((p) => p.healthy).length ?? 0
  const total = health.data?.data?.providers?.length ?? 0
  const live = health.data?.data?.mode

  return (
    <header className="shrink-0 px-4 pb-4 pt-5 lg:px-7 lg:pt-6">
      <div className="mx-auto flex w-full max-w-[1680px] items-end justify-between gap-4">
        <div className="min-w-0">
          <p className="text-[9px] font-medium uppercase tracking-[0.22em] text-accent">
            {meta.eyebrow}
          </p>
          <h1 className="mt-1 truncate text-[23px] font-semibold leading-tight tracking-[-0.03em] text-ink">
            {meta.title}
          </h1>
        </div>

        <div className="flex flex-wrap items-center justify-end gap-2">
          <span className="fx-chip" title="服务时间（UTC）">
            <span className="text-inkMuted">UTC</span>
            <span className="mono">{health.data?.data?.time_utc ? formatTimestamp(health.data.data.time_utc) : '—'}</span>
          </span>
          <span className="fx-chip" title="数据模式">
            <span className={`inline-block h-1.5 w-1.5 rounded-full ${live === 'live' ? 'bg-up' : 'bg-warn'}`} />
            <span className="mono uppercase tracking-wide text-accent">{live ? `MODE=${live}` : 'MODE=—'}</span>
          </span>
          <span className="fx-chip" title="数据源健康度">
            <span className="mono">{total > 0 ? `${healthy}/${total}` : '—'}</span>
            <span className="text-inkMuted">sources</span>
          </span>
          <div
            className="flex items-center gap-0.5 rounded-[8px] border border-line bg-panel p-0.5"
            role="group"
            aria-label="布局模式切换"
          >
            <button
              onClick={() => setMode('terminal')}
              aria-pressed={mode === 'terminal'}
              className={`h-6 rounded-[6px] px-2 text-[10.5px] font-medium transition-colors ${
                mode === 'terminal' ? 'bg-[color:var(--accent-soft)] text-accent' : 'text-inkMuted hover:text-ink'
              }`}
            >
              Terminal
            </button>
            <button
              onClick={() => setMode('modern')}
              aria-pressed={mode === 'modern'}
              className={`h-6 rounded-[6px] px-2 text-[10.5px] font-medium transition-colors ${
                mode === 'modern' ? 'bg-[color:var(--accent-soft)] text-accent' : 'text-inkMuted hover:text-ink'
              }`}
            >
              Modern
            </button>
          </div>
          <span
            className="grid h-[30px] w-[30px] place-items-center rounded-full border border-[#3a536d] bg-gradient-to-br from-[#263c57] to-[#122033] text-[9px] tracking-wide text-[#bfeaff]"
            aria-hidden="true"
          >
            FX
          </span>
        </div>
      </div>
    </header>
  )
}
