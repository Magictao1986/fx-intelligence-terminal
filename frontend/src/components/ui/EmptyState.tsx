export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div
      className="flex min-h-[120px] flex-col items-center justify-center gap-1.5 rounded-term border border-line bg-panel px-4 py-6 text-center"
      role="status"
    >
      <span className="text-lg text-inkMuted" aria-hidden="true">∅</span>
      <p className="text-sm text-ink2">{title}</p>
      {hint ? <p className="text-xs text-inkMuted">{hint}</p> : null}
    </div>
  )
}
