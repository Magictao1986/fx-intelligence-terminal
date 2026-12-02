import { describe, it, expect, beforeEach } from 'vitest'
import { useThemeStore } from '@/store/theme'

describe('theme layout persistence', () => {
  beforeEach(() => {
    localStorage.clear()
  })

  it('setMode persists to localStorage and applies data-theme', () => {
    useThemeStore.getState().setMode('modern')
    expect(localStorage.getItem('fx-terminal.theme')).toBe('modern')
    expect(document.documentElement.getAttribute('data-theme')).toBe('modern')

    useThemeStore.getState().setMode('terminal')
    expect(localStorage.getItem('fx-terminal.theme')).toBe('terminal')
    expect(document.documentElement.getAttribute('data-theme')).toBe('terminal')
  })

  it('toggle switches between terminal and modern', () => {
    useThemeStore.getState().setMode('terminal')
    useThemeStore.getState().toggle()
    expect(useThemeStore.getState().mode).toBe('modern')
    useThemeStore.getState().toggle()
    expect(useThemeStore.getState().mode).toBe('terminal')
  })
})
