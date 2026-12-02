import { useEffect, useMemo, useRef } from 'react'
import {
  createChart,
  CrosshairMode,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from 'lightweight-charts'
import { useCandles, useInstruments } from '@/api/hooks'
import { useCapabilityStore } from '@/store/capabilities'
import { boundaryError, boundaryStatus } from '@/lib/async'
import { AsyncBoundary } from '@/components/AsyncBoundary'
import { StatusBadge } from '@/components/StatusBadge'
import { Select } from '@/components/ui/Select'
import { Tabs } from '@/components/ui/Tabs'
import { chartPalette } from '@/lib/chartTheme'
import { ALL_TIMEFRAMES } from '@/lib/timeframes'
import { atr, bollinger, ema, macd, rsi, sma } from '@/lib/indicators'
import type { Candle } from '@/api/types'

export interface OverlayState {
  ema20: boolean
  ema50: boolean
  ema100: boolean
  ema200: boolean
  sma20: boolean
  sma50: boolean
  sma200: boolean
  bb: boolean
}

const MA_DEFS: { key: keyof OverlayState; period: number; kind: 'ema' | 'sma'; color: string }[] = [
  { key: 'ema20', period: 20, kind: 'ema', color: '#38BDF8' },
  { key: 'ema50', period: 50, kind: 'ema', color: '#F5A524' },
  { key: 'ema100', period: 100, kind: 'ema', color: '#16C784' },
  { key: 'ema200', period: 200, kind: 'ema', color: '#EA3943' },
  { key: 'sma20', period: 20, kind: 'sma', color: '#9AA5B4' },
  { key: 'sma50', period: 50, kind: 'sma', color: '#66707E' },
  { key: 'sma200', period: 200, kind: 'sma', color: '#E6EAF0' },
]

function toTime(t: string): UTCTimestamp {
  const ms = Date.parse(t)
  return ((Number.isNaN(ms) ? Date.now() : ms) / 1000) as UTCTimestamp
}

interface ChartPanelProps {
  symbol: string
  onSymbolChange: (s: string) => void
  timeframe: string
  onTimeframeChange: (tf: string) => void
  overlays: OverlayState
  subpanel: 'none' | 'rsi' | 'macd' | 'atr'
  linkedTime: number | null
  onCrosshairMove: (time: number | null) => void
}

export function ChartPanel({
  symbol,
  onSymbolChange,
  timeframe,
  onTimeframeChange,
  overlays,
  subpanel,
  linkedTime,
  onCrosshairMove,
}: ChartPanelProps) {
  const containerRef = useRef<HTMLDivElement>(null)
  const subRef = useRef<HTMLDivElement>(null)
  const chartApiRef = useRef<IChartApi | null>(null)
  const candleRef = useRef<ISeriesApi<'Candlestick'> | null>(null)
  const query = useCandles(symbol, timeframe)
  const instruments = useInstruments()
  const cap = useCapabilityStore()
  const pal = chartPalette()

  const candles: Candle[] = query.data?.data?.candles ?? []
  const allVolumeNull = candles.length > 0 && candles.every((c) => c.v == null)
  const closes = useMemo(() => candles.map((c) => c.c), [candles])

  const maSeries = useMemo(() => {
    const out: Record<string, { color: string; data: { time: UTCTimestamp; value: number }[] }> = {}
    for (const def of MA_DEFS) {
      if (!overlays[def.key]) continue
      const arr = def.kind === 'ema' ? ema(closes, def.period) : sma(closes, def.period)
      out[def.key] = {
        color: def.color,
        data: candles
          .map((c, i) => ({ time: toTime(c.t), value: arr[i] }))
          .filter((d): d is { time: UTCTimestamp; value: number } => d.value != null),
      }
    }
    return out
  }, [closes, candles, overlays])

  const bbSeries = useMemo(() => {
    if (!overlays.bb || closes.length === 0) return null
    const bb = bollinger(closes, 20, 2)
    const mk = (arr: (number | null)[]) =>
      candles.map((c, i) => ({ time: toTime(c.t), value: arr[i] })).filter((d): d is { time: UTCTimestamp; value: number } => d.value != null)
    return { middle: mk(bb.middle), upper: mk(bb.upper), lower: mk(bb.lower) }
  }, [closes, candles, overlays.bb])

  const subData = useMemo(() => {
    if (closes.length === 0) return null
    if (subpanel === 'rsi') return { kind: 'rsi' as const, rsi: rsi(closes, 14) }
    if (subpanel === 'macd') return { kind: 'macd' as const, macd: macd(closes) }
    if (subpanel === 'atr') return { kind: 'atr' as const, atr: atr(candles, 14) }
    return null
  }, [closes, candles, subpanel])

  // Main chart: candles + volume + overlays.
  useEffect(() => {
    if (!containerRef.current) return
    const chart = createChart(containerRef.current, {
      layout: { background: { color: 'transparent' }, textColor: pal.secondary, fontSize: 10 },
      grid: { vertLines: { color: pal.line }, horzLines: { color: pal.line } },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: pal.line },
      timeScale: { borderColor: pal.line, timeVisible: true, rightOffset: 4 },
      autoSize: true,
    })

    const candle: ISeriesApi<'Candlestick'> = chart.addCandlestickSeries({
      upColor: pal.up,
      downColor: pal.down,
      wickUpColor: pal.up,
      wickDownColor: pal.down,
      borderVisible: false,
    })
    chartApiRef.current = chart
    candleRef.current = candle
    candle.setData(candles.map((c) => ({ time: toTime(c.t), open: c.o, high: c.h, low: c.l, close: c.c })))

    if (!allVolumeNull) {
      const vol: ISeriesApi<'Histogram'> = chart.addHistogramSeries({ priceFormat: { type: 'volume' }, priceScaleId: '' })
      vol.setData(candles.map((c) => ({ time: toTime(c.t), value: c.v ?? 0, color: pal.line })))
    }

    for (const def of Object.values(maSeries)) {
      const line = chart.addLineSeries({ color: def.color, lineWidth: 1, priceLineVisible: false, lastValueVisible: false })
      line.setData(def.data)
    }

    if (bbSeries) {
      const mkLine = (arr: { time: UTCTimestamp; value: number }[], color: string, dashed = false) => {
        const line = chart.addLineSeries({ color, lineWidth: 1, priceLineVisible: false, lastValueVisible: false, lineStyle: dashed ? 2 : 0 })
        line.setData(arr)
      }
      mkLine(bbSeries.middle, pal.accent)
      mkLine(bbSeries.upper, pal.warn, true)
      mkLine(bbSeries.lower, pal.warn, true)
    }

    chart.subscribeCrosshairMove((param) => onCrosshairMove(param.time ? Number(param.time) : null))

    return () => {
      chart.remove()
      chartApiRef.current = null
      candleRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [symbol, timeframe, overlays, allVolumeNull])

  // Subpanel: independent lightweight-charts instance for RSI / MACD / ATR.
  useEffect(() => {
    if (!subRef.current || !subData) return
    const chart = createChart(subRef.current, {
      layout: { background: { color: 'transparent' }, textColor: pal.secondary, fontSize: 10 },
      grid: { vertLines: { color: 'transparent' }, horzLines: { color: pal.line } },
      rightPriceScale: { borderColor: pal.line },
      timeScale: { borderColor: pal.line, timeVisible: true },
      autoSize: true,
      height: 100,
    })

    if (subData.kind === 'rsi') {
      const line = chart.addLineSeries({ color: pal.accent, lineWidth: 1 })
      line.setData(candles.map((c, i) => ({ time: toTime(c.t), value: subData.rsi[i] })).filter((d) => d.value != null))
    } else if (subData.kind === 'macd') {
      const mk = (arr: (number | null)[], color: string) => {
        const line = chart.addLineSeries({ color, lineWidth: 1 })
        line.setData(candles.map((c, i) => ({ time: toTime(c.t), value: arr[i] })).filter((d) => d.value != null))
      }
      mk(subData.macd.macd, pal.accent)
      mk(subData.macd.signal, pal.warn)
      const hist = chart.addHistogramSeries({ priceFormat: { type: 'volume' } })
      hist.setData(
        candles.map((c, i) => ({
          time: toTime(c.t),
          value: subData.macd.hist[i] ?? 0,
          color: (subData.macd.hist[i] ?? 0) >= 0 ? pal.up : pal.down,
        })),
      )
    } else {
      const line = chart.addLineSeries({ color: pal.warn, lineWidth: 1 })
      line.setData(candles.map((c, i) => ({ time: toTime(c.t), value: subData.atr[i] })).filter((d) => d.value != null))
    }

    return () => chart.remove()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [subData])

  // Crosshair linkage across panels.
  useEffect(() => {
    const chart = chartApiRef.current
    const candle = candleRef.current
    if (!chart || !candle || linkedTime == null) return
    try {
      chart.setCrosshairPosition(0, linkedTime as UTCTimestamp, candle)
    } catch {
      /* out of range */
    }
  }, [linkedTime])

  const symbolOptions = (instruments.data?.data ?? []).map((i) => ({ value: i.symbol, label: i.display_name || i.symbol }))

  return (
    <section className="flex min-w-0 flex-col overflow-hidden rounded-term border border-line bg-panel">
      <header className="flex h-8 flex-wrap items-center gap-2 border-b border-line px-2">
        <Select value={symbol} onChange={(e) => onSymbolChange(e.target.value)} options={symbolOptions} aria-label="选择品种" />
        <Tabs
          items={ALL_TIMEFRAMES.map((tf) => ({
            key: tf,
            label: tf,
            disabled: !cap.isSupported(symbol, tf),
            tip: cap.isSupported(symbol, tf) ? undefined : '该数据源不支持此周期',
          }))}
          active={timeframe}
          onChange={onTimeframeChange}
        />
        <span className="ml-auto">
          <StatusBadge
            status={query.data?.data?.provenance?.status}
            provider={query.data?.data?.provenance?.provider}
            asOf={query.data?.data?.provenance?.received_timestamp}
          />
        </span>
      </header>
      <AsyncBoundary status={boundaryStatus(query, (d) => d.candles.length === 0)} error={boundaryError(query)}>
        <div ref={containerRef} className="h-[300px] w-full" />
        {subpanel !== 'none' && subData ? <div ref={subRef} className="h-[100px] w-full border-t border-line" /> : null}
        {allVolumeNull ? (
          <p className="border-t border-line px-2 py-1 text-[11px] text-inkMuted">现货外汇无统一成交量，已隐藏成交量面板。</p>
        ) : null}
      </AsyncBoundary>
    </section>
  )
}
