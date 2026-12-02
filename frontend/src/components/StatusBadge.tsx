import type { DataStatus } from '@/api/types'
import { formatTimestamp } from '@/lib/format'

const STATUS_META: Record<
  DataStatus,
  { label: string; icon: string; cls: string; tip: string }
> = {
  LIVE: {
    label: 'LIVE',
    icon: '●',
    cls: 'border-up text-up',
    tip: '实时行情：数据源已验证为真实推送',
  },
  DELAYED: {
    label: 'DELAYED',
    icon: '◐',
    cls: 'border-warn text-warn',
    tip: '延时行情：存在延迟（通常 10–15 分钟）',
  },
  EOD: {
    label: 'EOD',
    icon: '■',
    cls: 'border-ink2 text-ink2',
    tip: '日终数据：当日收盘后定稿',
  },
  REFERENCE: {
    label: 'REFERENCE',
    icon: '◈',
    cls: 'border-warn text-warn',
    tip: '参考汇率：官方/央行日度参考价，非实时报价',
  },
  HISTORICAL: {
    label: 'HISTORICAL',
    icon: '▤',
    cls: 'border-ink2 text-ink2',
    tip: '历史数据：用于回测与长周期分析',
  },
  SIMULATED: {
    label: 'SIMULATED',
    icon: '✦',
    cls: 'border-[#C084FC] text-[#C084FC]',
    tip: '模拟数据：仅用于开发与演示，非真实行情',
  },
  UNAVAILABLE: {
    label: 'UNAVAILABLE',
    icon: '—',
    cls: 'border-dashed border-unavail text-unavail',
    tip: '暂无可用数据源：缺少凭证或上游不可用',
  },
}

export interface StatusBadgeProps {
  status: DataStatus | string | undefined
  provider?: string | null
  asOf?: string | null
  className?: string
}

/**
 * Status badge: colour alone is never the only signal — icon + label + tooltip
 * are always rendered. Provider and as-of timestamp are shown alongside when given.
 */
export function StatusBadge({ status, provider, asOf, className = '' }: StatusBadgeProps) {
  const meta = STATUS_META[(status as DataStatus) ?? 'UNAVAILABLE'] ?? STATUS_META.UNAVAILABLE
  return (
    <span className={`inline-flex items-center gap-1.5 ${className}`}>
      <span
        className={`tip inline-flex items-center gap-1 rounded-term border px-1.5 py-0.5 text-[11px] font-medium ${meta.cls}`}
        data-tip={meta.tip}
        role="img"
        aria-label={`数据状态：${meta.label}`}
      >
        <span aria-hidden="true">{meta.icon}</span>
        <span className="mono">{meta.label}</span>
      </span>
      {provider ? (
        <span className="text-[11px] text-ink2" aria-label={`数据源：${provider}`}>
          {provider}
        </span>
      ) : null}
      {asOf ? (
        <span className="mono text-[11px] text-inkMuted" aria-label={`更新时间：${asOf}`}>
          {formatTimestamp(asOf)}
        </span>
      ) : null}
    </span>
  )
}
