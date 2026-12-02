/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        base: 'var(--bg-base)',
        panel: 'var(--bg-panel)',
        panelAlt: 'var(--bg-panel-alt)',
        line: 'var(--border-subtle)',
        ink: 'var(--text-primary)',
        ink2: 'var(--text-secondary)',
        inkMuted: 'var(--text-muted)',
        accent: 'var(--accent-primary)',
        warm: 'var(--accent-warm)',
        up: 'var(--semantic-up)',
        down: 'var(--semantic-down)',
        warn: 'var(--semantic-warn)',
        unavail: 'var(--semantic-unavailable)',
      },
      fontFamily: {
        ui: ['-apple-system', 'Segoe UI', 'Roboto', 'Helvetica Neue', 'Arial', 'sans-serif'],
        mono: ['JetBrains Mono', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      borderRadius: {
        term: 'var(--radius)',
        modern: '12px',
      },
    },
  },
  plugins: [],
}
