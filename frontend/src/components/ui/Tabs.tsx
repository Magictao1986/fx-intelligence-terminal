export interface TabItem {
  key: string
  label: string
  disabled?: boolean
  tip?: string
}

interface TabsProps {
  items: TabItem[]
  active: string
  onChange: (key: string) => void
}

export function Tabs({ items, active, onChange }: TabsProps) {
  return (
    <div className="flex flex-wrap items-center gap-1" role="tablist">
      {items.map((item) => {
        const selected = item.key === active
        return (
          <button
            key={item.key}
            role="tab"
            aria-selected={selected}
            disabled={item.disabled}
            title={item.tip}
            onClick={() => !item.disabled && onChange(item.key)}
            className={`tip h-7 rounded-term border px-2.5 text-xs font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${
              selected
                ? 'border-accent bg-accent/10 text-accent'
                : 'border-line text-ink2 hover:text-ink'
            }`}
            data-tip={item.tip}
          >
            {item.label}
          </button>
        )
      })}
    </div>
  )
}
