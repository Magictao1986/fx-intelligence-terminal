import { NavLink } from 'react-router-dom'
import { useHealth } from '@/api/hooks'
import { formatTimestamp } from '@/lib/format'

export const NAV_ITEMS = [
  { to: '/', label: 'Dashboard', icon: '◧' },
  { to: '/strength', label: '货币强弱', icon: '≋' },
  { to: '/charts', label: 'K 线图表', icon: '∿' },
  { to: '/correlation', label: '相关性', icon: '▦' },
  { to: '/volatility', label: '波动率', icon: '≀' },
  { to: '/macro', label: '宏观 + COT', icon: '▤' },
  { to: '/watchlist', label: '关注列表', icon: '★' },
  { to: '/workspace', label: '工作区', icon: '⊞' },
  { to: '/system', label: '系统状态', icon: '⚙' },
]

export function Sidebar() {
  const health = useHealth()
  const healthy = health.data?.data?.providers?.filter((p) => p.healthy).length ?? 0
  const total = health.data?.data?.providers?.length ?? 0
  const ok = total > 0 && healthy === total
  const mode = health.data?.data?.mode

  return (
    <aside className="fx-sidebar hidden w-[236px] shrink-0 flex-col px-[15px] py-[22px] lg:flex">
      <div className="flex items-center gap-3 px-2">
        <span className="fx-logo" aria-hidden="true">◈</span>
        <div className="min-w-0">
          <p className="truncate text-[13px] font-bold tracking-[0.05em] text-ink">FX INTELLIGENCE</p>
          <p className="mt-0.5 text-[9px] uppercase tracking-[0.19em] text-inkMuted">Terminal v1.0</p>
        </div>
      </div>

      <nav className="mt-7 flex-1 overflow-y-auto" aria-label="主导航">
        <p className="px-3 pb-2 text-[9px] uppercase tracking-[0.18em] text-inkMuted">Navigation</p>
        <ul className="grid gap-1">
          {NAV_ITEMS.map((item) => (
            <li key={item.to}>
              <NavLink
                to={item.to}
                end={item.to === '/'}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-[8px] border border-transparent px-3 py-2.5 text-[12.5px] transition-colors ${
                    isActive ? 'fx-nav-active' : 'text-ink2 hover:bg-panelAlt hover:text-ink'
                  }`
                }
              >
                <span className="w-4 text-center text-[13px] opacity-85" aria-hidden="true">{item.icon}</span>
                <span>{item.label}</span>
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <div className="mt-auto rounded-[10px] border border-line bg-panel/70 p-3">
        <div className="flex items-center justify-between text-[10.5px] text-ink2">
          <span className="flex items-center gap-1.5">
            <i className={`inline-block h-1.5 w-1.5 rounded-full ${ok ? 'bg-up shadow-[0_0_10px_var(--semantic-up)]' : 'bg-warn'}`} />
            {ok ? 'All sources healthy' : total > 0 ? `${healthy}/${total} sources healthy` : 'Connecting…'}
          </span>
          <span className="mono text-[9px] uppercase text-inkMuted">{mode ?? '—'}</span>
        </div>
        <p className="mt-2 text-[9.5px] text-inkMuted">
          {health.data?.data?.time_utc ? `Last sync ${formatTimestamp(health.data.data.time_utc)}` : 'Waiting for backend'}
        </p>
      </div>
    </aside>
  )
}
