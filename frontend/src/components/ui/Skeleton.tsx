export function Skeleton({ height = 120, rows = 3 }: { height?: number; rows?: number }) {
  return (
    <div
      className="flex w-full flex-col gap-2 rounded-term border border-line bg-panelAlt p-3"
      style={{ minHeight: height }}
      aria-label="加载中"
      role="status"
    >
      {Array.from({ length: rows }).map((_, i) => (
        <div
          key={i}
          className="animate-pulse rounded-term bg-line"
          style={{ height: 14, width: `${88 - i * 12}%` }}
        />
      ))}
    </div>
  )
}
