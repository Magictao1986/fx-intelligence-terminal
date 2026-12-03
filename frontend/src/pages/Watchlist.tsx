import { useEffect, useMemo, useState } from 'react'
import {
  useAddWatchlist,
  useCorrelation,
  useInstruments,
  useQuotes,
  useRemoveWatchlist,
  useReorderWatchlist,
  useStrength,
  useVolatility,
  useWatchlist,
} from '@/api/hooks'
import { ApiError } from '@/api/client'
import { Card } from '@/components/ui/Card'
import { Button } from '@/components/ui/Button'
import { AsyncBoundary } from '@/components/AsyncBoundary'
import { StatusBadge } from '@/components/StatusBadge'
import { DataTable } from '@/components/ui/DataTable'
import { boundaryError, boundaryStatus } from '@/lib/async'
import { formatPct, formatPrice, toneClass, changeTone } from '@/lib/format'
import type { Quote, VolatilityRow } from '@/api/types'

export default function Watchlist() {
  const watchlist = useWatchlist()
  const add = useAddWatchlist()
  const remove = useRemoveWatchlist()
  const reorder = useReorderWatchlist()
  const instruments = useInstruments()
  const [input, setInput] = useState('')
  const [dragIndex, setDragIndex] = useState<number | null>(null)

  const symbols = watchlist.data?.data?.items?.map((i) => i.symbol) ?? []
  const quotes = useQuotes(symbols)
  const strength = useStrength('1D')
  const vol = useVolatility('1D', 20)
  const corr = useCorrelation(symbols.length >= 2 ? symbols : [], 100, 'pearson')

  const [order, setOrder] = useState<string[]>(symbols)
  useEffect(() => setOrder(symbols), [symbols])

  const instrumentSymbols = useMemo(() => new Set((instruments.data?.data ?? []).map((i) => i.symbol)), [instruments.data])

  const strengthMap = useMemo(() => {
    const m = new Map<string, number>()
    ;(strength.data?.data?.currencies ?? []).forEach((c) => { if (c.strength != null) m.set(c.currency, c.strength) })
    return m
  }, [strength.data])

  const volMap = useMemo(() => {
    const m = new Map<string, VolatilityRow>()
    ;(vol.data?.data ?? []).forEach((r) => m.set(r.symbol, r))
    return m
  }, [vol.data])

  const corrMap = useMemo(() => {
    const m = new Map<string, number>()
    const matrix = corr.data?.data?.matrix ?? []
    const syms = corr.data?.data?.symbols ?? []
    syms.forEach((s, i) => syms.forEach((t, j) => { if (i !== j) m.set(`${s}|${t}`, matrix[i]?.[j] ?? NaN) }))
    return m
  }, [corr.data])

  const quoteMap = useMemo(() => new Map((quotes.data?.data ?? []).map((q) => [q.symbol, q])), [quotes.data])

  const submitAdd = () => {
    const symbol = input.trim().toUpperCase()
    if (!symbol) return
    add.mutate(symbol)
    setInput('')
  }

  const onDrop = (target: number) => {
    if (dragIndex == null || dragIndex === target) return
    const next = [...order]
    const [moved] = next.splice(dragIndex, 1)
    next.splice(target, 0, moved)
    setOrder(next)
    reorder.mutate(next)
    setDragIndex(null)
  }

  const addError = add.error as ApiError | null

  const columns = [
    {
      key: 'drag',
      title: '',
      render: () => <span className="cursor-grab text-inkMuted" aria-hidden="true">⋮⋮</span>,
    },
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
      key: 'change_pct',
      title: '涨跌幅',
      align: 'right' as const,
      render: (q: Quote) => (
        <span className={`num ${toneClass(changeTone(q.change_pct))}`}>{formatPct(q.change_pct)}</span>
      ),
    },
    {
      key: 'strength',
      title: '基准币强弱',
      align: 'right' as const,
      render: (q: Quote) => {
        const cur = q.symbol.slice(0, 3)
        const v = strengthMap.get(cur)
        return <span className={`num ${v == null ? 'text-inkMuted' : v >= 0 ? 'text-up' : 'text-down'}`}>{v == null ? '—' : v.toFixed(3)}</span>
      },
    },
    {
      key: 'vol',
      title: 'ATR%',
      align: 'right' as const,
      render: (q: Quote) => {
        const r = volMap.get(q.symbol)
        return <span className="num text-ink2">{r ? `${r.atr_pct.toFixed(2)}%` : '—'}</span>
      },
    },
    {
      key: 'corr',
      title: '相关性摘要',
      align: 'right' as const,
      render: (q: Quote) => {
        const other = order.find((s) => s !== q.symbol)
        const v: number | undefined = other ? corrMap.get(`${q.symbol}|${other}`) : undefined
        return <span className="num text-ink2">{v == null || Number.isNaN(v) ? '—' : v.toFixed(2)}</span>
      },
    },
    {
      key: 'status',
      title: '状态',
      render: (q: Quote) => <StatusBadge status={q.status} provider={q.provider} />,
    },
    {
      key: 'actions',
      title: '',
      render: (q: Quote) => (
        <Button variant="danger" size="sm" onClick={() => remove.mutate(q.symbol)} aria-label={`删除 ${q.symbol}`}>
          删除
        </Button>
      ),
    },
  ]

  const rows = order.map((s) => quoteMap.get(s)).filter((q): q is Quote => !!q)

  return (
    <div className="flex flex-col gap-3">
      <Card title="添加品种" bodyClassName="gap-2">
        <div className="flex flex-wrap items-center gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && submitAdd()}
            list="instrument-symbols"
            placeholder="输入或选择品种，如 EURUSD"
            className="h-9 w-56 rounded-term border border-line bg-panelAlt px-3 text-sm mono"
            aria-label="品种代码"
          />
          <datalist id="instrument-symbols">
            {(instruments.data?.data ?? []).map((i) => (
              <option key={i.symbol} value={i.symbol}>{i.display_name}</option>
            ))}
          </datalist>
          <Button variant="primary" onClick={submitAdd} disabled={add.isPending}>
            添加
          </Button>
          {instrumentSymbols.size > 0 && input && !instrumentSymbols.has(input.trim().toUpperCase()) ? (
            <span className="text-xs text-warn">本地品种表中未找到，仍将提交后端校验。</span>
          ) : null}
          {addError ? (
            <span className="text-xs text-down" role="alert">
              [{addError.code}] {addError.message}
            </span>
          ) : null}
        </div>
      </Card>

      <Card title={`关注列表（${rows.length}）`} badge={<StatusBadge status={watchlist.data?.meta.status} provider={watchlist.data?.meta.provider} />}>
        <AsyncBoundary status={boundaryStatus(watchlist, (d) => d.items.length === 0)} error={boundaryError(watchlist)} emptyMessage="关注列表为空，先添加品种。">
          <DataTable
            columns={columns}
            rows={rows}
            rowKey={(q) => q.symbol}
            rowDraggable
            onRowDragStart={setDragIndex}
            onRowDrop={onDrop}
          />
          {rows.length > 1 ? (
            <p className="mt-1 text-[11px] text-inkMuted">拖拽行首 ⋮⋮ 可排序，保存顺序到后端。</p>
          ) : null}
        </AsyncBoundary>
      </Card>
    </div>
  )
}


