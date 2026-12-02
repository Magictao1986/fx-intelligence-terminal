import type { ReactNode } from 'react'

export interface CardProps {
  title?: ReactNode
  badge?: ReactNode
  actions?: ReactNode
  children: ReactNode
  className?: string
  bodyClassName?: string
}

/** Glass panel card: 40px header (title + badge/actions) over a gradient surface. */
export function Card({ title, badge, actions, children, className = '', bodyClassName = '' }: CardProps) {
  return (
    <section className={`fx-panel flex min-w-0 flex-col overflow-hidden ${className}`}>
      {title || badge || actions ? (
        <header className="flex min-h-10 items-center gap-2 border-b border-line px-4 py-2">
          {title ? (
            <h3 className="min-w-0 flex-1 truncate text-[12.5px] font-semibold tracking-[0.01em] text-ink">{title}</h3>
          ) : (
            <span className="flex-1" />
          )}
          {badge}
          {actions}
        </header>
      ) : null}
      <div className={`flex min-h-0 flex-1 flex-col p-3.5 ${bodyClassName}`}>{children}</div>
    </section>
  )
}
