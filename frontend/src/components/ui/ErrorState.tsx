import { Button } from './Button'

export function ErrorState({
  title,
  message,
  code,
  onRetry,
}: {
  title: string
  message: string
  code?: string
  onRetry?: () => void
}) {
  return (
    <div
      className="flex min-h-[120px] flex-col items-center justify-center gap-2 rounded-term border border-down/40 bg-panel px-4 py-6 text-center"
      role="alert"
    >
      <span className="text-lg text-down" aria-hidden="true">⚠</span>
      <p className="text-sm font-medium text-ink">{title}</p>
      <p className="max-w-md text-xs text-ink2">{message}</p>
      {code ? <span className="mono rounded-term border border-line px-1.5 py-0.5 text-[11px] text-inkMuted">{code}</span> : null}
      {onRetry ? (
        <Button variant="ghost" size="sm" onClick={onRetry}>
          重试
        </Button>
      ) : null}
    </div>
  )
}
