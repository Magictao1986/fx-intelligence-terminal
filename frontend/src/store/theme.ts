import { create } from 'zustand'

export type ThemeMode = 'terminal' | 'modern'

const STORAGE_KEY = 'fx-terminal.theme'

function readInitial(): ThemeMode {
  try {
    const v = localStorage.getItem(STORAGE_KEY)
    if (v === 'terminal' || v === 'modern') return v
  } catch {
    /* ignore */
  }
  return 'terminal'
}

function applyTheme(mode: ThemeMode) {
  if (typeof document !== 'undefined') {
    document.documentElement.setAttribute('data-theme', mode)
  }
}

applyTheme(readInitial())

interface ThemeState {
  mode: ThemeMode
  setMode: (mode: ThemeMode) => void
  toggle: () => void
}

export const useThemeStore = create<ThemeState>((set, get) => ({
  mode: readInitial(),
  setMode: (mode) => {
    applyTheme(mode)
    try {
      localStorage.setItem(STORAGE_KEY, mode)
    } catch {
      /* ignore */
    }
    set({ mode })
  },
  toggle: () => {
    const next: ThemeMode = get().mode === 'terminal' ? 'modern' : 'terminal'
    get().setMode(next)
  },
}))
