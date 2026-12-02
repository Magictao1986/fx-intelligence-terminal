import { Component, type ErrorInfo, type ReactNode } from 'react'

interface Props {
  children: ReactNode
  title?: string
}

interface State {
  error: Error | null
  stack: string
}

/**
 * Last line of defence: a rendering crash must degrade to a readable card,
 * never to a blank/black page with no explanation.
 */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null, stack: '' }

  static getDerivedStateFromError(error: Error): State {
    return { error, stack: '' }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    // Keep the technical detail in the console for debugging, show a short message in UI.
    console.error('[FX] render error:', error, info.componentStack)
    this.setState({ stack: info.componentStack ?? '' })
  }

  private reset = () => this.setState({ error: null })

  render() {
    const { error } = this.state
    if (!error) return this.props.children
    return (
      <div role="alert" className="rounded-term border border-line bg-panel p-4">
        <p className="text-sm font-medium text-down">{this.props.title ?? '页面渲染出错'}</p>
        <p className="mt-1 break-all font-mono text-xs text-inkMuted">{error.message || String(error)}</p>
        <p className="mt-1 text-xs text-inkMuted">
          页面其余部分仍可用；如果重试无效，请按 Ctrl+F5 强制刷新。
        </p>
        {this.state.stack ? (
          <pre style={{ marginTop: 8, maxHeight: 260, overflow: 'auto', whiteSpace: 'pre-wrap', font: '12px/1.45 ui-monospace,Consolas,monospace', color: '#9aa5b4' }}>
            {this.state.stack}
          </pre>
        ) : null}
        <div className="mt-3 flex gap-2">
          <button
            type="button"
            onClick={this.reset}
            className="h-7 rounded-term border border-line px-3 text-xs text-ink2 hover:text-ink"
          >
            重试
          </button>
          <button
            type="button"
            onClick={() => window.location.reload()}
            className="h-7 rounded-term border border-line px-3 text-xs text-ink2 hover:text-ink"
          >
            刷新页面
          </button>
        </div>
      </div>
    )
  }
}
