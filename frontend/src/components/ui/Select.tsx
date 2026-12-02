import type { SelectHTMLAttributes } from 'react'

export interface SelectOption {
  value: string
  label: string
  disabled?: boolean
  hint?: string
}

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  options: SelectOption[]
}

export function Select({ options, className = '', ...rest }: SelectProps) {
  return (
    <select
      className={`h-7 rounded-term border border-line bg-panelAlt px-2 text-xs text-ink focus-visible:outline-accent disabled:cursor-not-allowed disabled:opacity-40 ${className}`}
      {...rest}
    >
      {options.map((opt) => (
        <option key={opt.value} value={opt.value} disabled={opt.disabled} title={opt.hint}>
          {opt.label}
        </option>
      ))}
    </select>
  )
}
