import { useHealth } from '@/api/hooks'

/**
 * Persistent top banner shown when the backend runs in demo mode.
 * SIMULATED data — development/demo only, never real market prices.
 */
export function DemoBanner() {
  const health = useHealth()
  const isDemo = health.data?.data?.mode === 'demo'
  if (!isDemo) return null
  return (
    <div
      className="flex shrink-0 items-center gap-2 border-b border-down/30 bg-down/10 px-4 py-1 text-[11px] lg:px-7 font-medium text-down"
      role="alert"
    >
      <span aria-hidden="true">⚠</span>
      <span>
        SIMULATED DATA — 仅用于开发与演示，非真实行情
      </span>
    </div>
  )
}
