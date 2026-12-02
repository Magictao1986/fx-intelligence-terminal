import { create } from 'zustand'
import type { CapabilitiesMap, CapabilityEntry, DataStatus } from '@/api/types'

interface CapabilityState {
  capabilities: CapabilitiesMap
  loaded: boolean
  setCapabilities: (caps: CapabilitiesMap) => void
  entryOf: (symbol: string) => CapabilityEntry | undefined
  timeframesOf: (symbol: string) => string[]
  isSupported: (symbol: string, timeframe: string) => boolean
  statusOf: (symbol: string) => DataStatus | undefined
}

export const useCapabilityStore = create<CapabilityState>((set, get) => ({
  capabilities: {},
  loaded: false,
  setCapabilities: (caps) => set({ capabilities: caps ?? {}, loaded: true }),
  entryOf: (symbol) => get().capabilities[symbol],
  timeframesOf: (symbol) => get().entryOf(symbol)?.timeframes ?? [],
  isSupported: (symbol, timeframe) => {
    const entry = get().entryOf(symbol)
    if (!entry) return true // unknown: do not disable before matrix loads
    return entry.timeframes.includes(timeframe)
  },
  statusOf: (symbol) => get().entryOf(symbol)?.status,
}))
