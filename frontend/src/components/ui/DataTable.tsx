import type { ReactNode } from 'react'
import { EmptyState } from './EmptyState'

export interface Column<T> {
  key: string
  title: ReactNode
  align?: 'left' | 'right' | 'center'
  render?: (row: T, index: number) => ReactNode
  className?: string
}

interface DataTableProps<T> {
  columns: Column<T>[]
  rows: T[]
  rowKey: (row: T, index: number) => string
  emptyTitle?: string
  dense?: boolean
  rowDraggable?: boolean
  onRowDragStart?: (index: number) => void
  onRowDrop?: (index: number) => void
}

export function DataTable<T>({
  columns,
  rows,
  rowKey,
  emptyTitle = '暂无记录',
  dense = true,
  rowDraggable = false,
  onRowDragStart,
  onRowDrop,
}: DataTableProps<T>) {
  if (rows.length === 0) return <EmptyState title={emptyTitle} />
  const alignCls = (a?: 'left' | 'right' | 'center') =>
    a === 'right' ? 'text-right' : a === 'center' ? 'text-center' : 'text-left'
  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-xs">
        <thead>
          <tr className="border-b border-line bg-panelAlt">
            {columns.map((c) => (
              <th
                key={c.key}
                scope="col"
                className={`px-2 py-1.5 text-[11px] font-medium uppercase tracking-wide text-inkMuted ${alignCls(c.align)}`}
              >
                {c.title}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr
              key={rowKey(row, i)}
              draggable={rowDraggable}
              onDragStart={() => onRowDragStart?.(i)}
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault()
                onRowDrop?.(i)
              }}
              className={`border-b border-line/60 hover:bg-panelAlt ${dense ? 'row-terminal' : ''} ${rowDraggable ? 'cursor-grab' : ''}`}
            >
              {columns.map((c, ci) => (
                <td
                  key={c.key}
                  scope={ci === 0 ? 'rowheader' : undefined}
                  className={`px-2 ${alignCls(c.align)} ${c.className ?? ''}`}
                >
                  {c.render ? (
                    c.render(row, i)
                  ) : (
                    String((row as Record<string, unknown>)[c.key] ?? '—')
                  )}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
