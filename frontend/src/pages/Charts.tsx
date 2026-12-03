import { useState } from 'react'
import { Card } from '@/components/ui/Card'
import { Tabs } from '@/components/ui/Tabs'
import { Select } from '@/components/ui/Select'
import { ChartPanel, type OverlayState } from '@/components/charts/ChartPanel'

const PANEL_DEFS: { key: keyof OverlayState; label: string }[] = [
  { key: 'ema20', label: 'EMA20' },
  { key: 'ema50', label: 'EMA50' },
  { key: 'ema100', label: 'EMA100' },
  { key: 'ema200', label: 'EMA200' },
  { key: 'sma20', label: 'SMA20' },
  { key: 'sma50', label: 'SMA50' },
  { key: 'sma200', label: 'SMA200' },
  { key: 'bb', label: 'Bollinger' },
]

export default function Charts() {
  const [layout, setLayout] = useState<'1x2' | '2x2'>('2x2')
  const [symbols, setSymbols] = useState<string[]>(['EURUSD', 'GBPUSD', 'USDJPY', 'XAUUSD'])
  const [timeframe, setTimeframe] = useState('1D')
  const [overlays, setOverlays] = useState<OverlayState>({
    ema20: true,
    ema50: false,
    ema100: false,
    ema200: false,
    sma20: false,
    sma50: false,
    sma200: false,
    bb: false,
  })
  const [subpanel, setSubpanel] = useState<'none' | 'rsi' | 'macd' | 'atr'>('rsi')
  const [linkedTime, setLinkedTime] = useState<number | null>(null)

  const panelCount = layout === '2x2' ? 4 : 2
  const panels = symbols.slice(0, panelCount)

  const setPanelSymbol = (index: number, symbol: string) =>
    setSymbols((prev) => {
      const next = [...prev]
      next[index] = symbol
      return next
    })

  return (
    <div className="flex flex-col gap-3">
      <Card bodyClassName="gap-2">
        <div className="flex flex-wrap items-center gap-3">
          <Tabs
            items={[
              { key: '1x2', label: '1 × 2' },
              { key: '2x2', label: '2 × 2' },
            ]}
            active={layout}
            onChange={(k) => setLayout(k as '1x2' | '2x2')}
          />
          <label className="flex items-center gap-1.5 text-xs text-ink2">
            副图
            <Select
              value={subpanel}
              onChange={(e) => setSubpanel(e.target.value as typeof subpanel)}
              options={[
                { value: 'none', label: '无' },
                { value: 'rsi', label: 'RSI(14)' },
                { value: 'macd', label: 'MACD' },
                { value: 'atr', label: 'ATR(14)' },
              ]}
            />
          </label>
          <div className="flex flex-wrap items-center gap-2">
            {PANEL_DEFS.map((def) => (
              <label key={def.key} className="flex items-center gap-1 text-xs text-ink2">
                <input
                  type="checkbox"
                  checked={overlays[def.key]}
                  onChange={(e) => setOverlays((prev) => ({ ...prev, [def.key]: e.target.checked }))}
                />
                {def.label}
              </label>
            ))}
          </div>
        </div>
      </Card>

      <div className={`grid grid-cols-1 gap-3 ${layout === '2x2' ? 'xl:grid-cols-2' : 'xl:grid-cols-2'}`}>
        {panels.map((symbol, i) => (
          <ChartPanel
            key={`${i}-${symbol}`}
            symbol={symbol}
            onSymbolChange={(s) => setPanelSymbol(i, s)}
            timeframe={timeframe}
            onTimeframeChange={setTimeframe}
            overlays={overlays}
            subpanel={subpanel}
            linkedTime={linkedTime}
            onCrosshairMove={setLinkedTime}
          />
        ))}
      </div>
    </div>
  )
}
