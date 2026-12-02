import type { ReactNode } from 'react'

export function Tooltip({ label, children }: { label: string; children: ReactNode }) {
  return (
    <span className="tip inline-flex" data-tip={label}>
      {children}
    </span>
  )
}
