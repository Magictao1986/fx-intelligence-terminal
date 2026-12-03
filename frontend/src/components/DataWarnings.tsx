/** Surface coverage/stale warnings; never present a partial ranking as complete. */
export function DataWarnings({ warnings }: { warnings?: string[] }) {
  if (!warnings?.length) return null
  return (
    <div role="status" className="rounded-term border border-warm/40 bg-panelAlt px-3 py-2 text-xs text-warm">
      {warnings.join(' · ')}
    </div>
  )
}
