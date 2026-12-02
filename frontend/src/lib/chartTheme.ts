export function cssVar(name: string): string {
  if (typeof document === 'undefined') return ''
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim()
}

export function chartPalette() {
  return {
    text: cssVar('--text-primary') || '#E6EAF0',
    secondary: cssVar('--text-secondary') || '#9AA5B4',
    muted: cssVar('--text-muted') || '#66707E',
    line: cssVar('--border-subtle') || '#232A33',
    up: cssVar('--semantic-up') || '#16C784',
    down: cssVar('--semantic-down') || '#EA3943',
    accent: cssVar('--accent-primary') || '#38BDF8',
    warn: cssVar('--semantic-warn') || '#F5A524',
    unavailable: cssVar('--semantic-unavailable') || '#6B7280',
  }
}
