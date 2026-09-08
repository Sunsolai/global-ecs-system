// React 错误边界：捕获子树渲染错误

import { Component, type ErrorInfo, type ReactNode } from 'react'

interface Props {
  children: ReactNode
  fallback?: (error: Error, retry: () => void) => ReactNode
}

interface State {
  error: Error | null
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('ErrorBoundary caught:', error, info)
  }

  retry = () => this.setState({ error: null })

  render() {
    const { error } = this.state
    if (error) {
      if (this.props.fallback) return this.props.fallback(error, this.retry)
      return (
        <div className="error-boundary" role="alert">
          <h2>页面发生错误</h2>
          <p>{error.message}</p>
          <button type="button" onClick={this.retry}>重试</button>
        </div>
      )
    }
    return this.props.children
  }
}
