import type { ButtonHTMLAttributes } from 'react'

type Variant = 'primary' | 'ghost' | 'outline' | 'danger'
type Size = 'sm' | 'md'

const VARIANTS: Record<Variant, string> = {
  primary: 'bg-accent text-white hover:opacity-90 border border-accent',
  ghost: 'border border-line text-ink2 hover:text-ink hover:border-inkMuted bg-transparent',
  outline: 'border border-accent text-accent hover:bg-accent/10 bg-transparent',
  danger: 'border border-down text-down hover:bg-down/10 bg-transparent',
}

const SIZES: Record<Size, string> = {
  sm: 'h-7 px-2 text-xs rounded-term',
  md: 'h-9 px-3 text-[13px] rounded-term',
}

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant
  size?: Size
}

export function Button({
  variant = 'ghost',
  size = 'md',
  className = '',
  ...rest
}: ButtonProps) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-1.5 font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
      {...rest}
    />
  )
}
