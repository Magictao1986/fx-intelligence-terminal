import { useEffect, useRef, useState } from 'react'
import * as echarts from 'echarts'
import { useThemeStore } from '@/store/theme'

export interface EChartProps {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  option: any
  className?: string
  onReady?: (chart: echarts.ECharts) => void
}

/**
 * Thin ECharts wrapper: init once, resize observer, re-apply option on change/theme switch.
 * A chart failure must not unmount the page: it degrades to an inline notice.
 */
export function EChart({ option, className = '', onReady }: EChartProps) {
  const ref = useRef<HTMLDivElement>(null)
  const chartRef = useRef<echarts.ECharts | null>(null)
  const mode = useThemeStore((s) => s.mode)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    let chart: echarts.ECharts | null = null
    let ro: ResizeObserver | null = null
    try {
      chart = echarts.init(el, undefined, { renderer: 'canvas' })
    } catch (err) {
      setError((err as Error)?.message ?? '图表初始化失败')
      return
    }
    chartRef.current = chart
    onReady?.(chart)
    try {
      ro = new ResizeObserver(() => {
        try {
          chart?.resize()
        } catch {
          /* ignore resize race during unmount */
        }
      })
      ro.observe(el)
    } catch {
      /* ResizeObserver is optional */
    }
    return () => {
      ro?.disconnect()
      try {
        chart?.dispose()
      } catch {
        /* ignore */
      }
      chartRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const chart = chartRef.current
    if (!chart) return
    try {
      chart.setOption(option as echarts.EChartsOption, { notMerge: true })
      setError(null)
    } catch (err) {
      setError((err as Error)?.message ?? '图表配置无效')
    }
  }, [option, mode])

  if (error) {
    return (
      <div className={`echart-root flex min-h-[160px] items-center justify-center ${className}`}>
        <p className="px-3 text-center text-xs text-inkMuted">
          图表渲染失败：{error}
          <br />
          表格数据仍然可用。
        </p>
      </div>
    )
  }

  return <div ref={ref} className={`echart-root ${className}`} />
}
