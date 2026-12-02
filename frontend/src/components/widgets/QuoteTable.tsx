import type { Quote } from '@/api/types'
import { DataTable } from '@/components/ui/DataTable'
import { StatusBadge } from '@/components/StatusBadge'
import { changeTone, formatChange, formatPct, formatPrice, toneClass } from '@/lib/format'

export function QuoteTable({ quotes }: { quotes: Quote[] }) {
  const columns = [
    {
      key: 'symbol',
      title: '品种',
      render: (q: Quote) => <span className="mono font-medium text-ink">{q.symbol}</span>,
    },
    {
      key: 'price',
      title: '价格',
      align: 'right' as const,
      render: (q: Quote) => <span className="num">{formatPrice(q.price, q.symbol)}</span>,
    },
    {
      key: 'change',
      title: '涨跌',
      align: 'right' as const,
      render: (q: Quote) => (
        <span className={`num ${toneClass(changeTone(q.change))}`}>{formatChange(q.change, q.symbol)}</span>
      ),
    },
    {
      key: 'change_pct',
      title: '涨跌幅',
      align: 'right' as const,
      render: (q: Quote) => (
        <span className={`num ${toneClass(changeTone(q.change_pct))}`}>{formatPct(q.change_pct)}</span>
      ),
    },
    {
      key: 'status',
      title: '状态',
      render: (q: Quote) => (
        <StatusBadge status={q.status} />
      ),
    },
  ]
  return <DataTable columns={columns} rows={quotes} rowKey={(q) => q.symbol} emptyTitle="暂无报价" />
}
