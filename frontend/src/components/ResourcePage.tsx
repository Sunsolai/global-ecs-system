// 上下文页面共用的标题壳

import type { ReactNode } from 'react'

export function ResourcePage({
  title,
  subtitle,
  error,
  children,
}: {
  title: string
  subtitle?: string
  error?: string | null
  children: ReactNode
}) {
  return (
    <div className="resource-page">
      <header className="page-header">
        <h1>{title}</h1>
        {subtitle ? <p className="page-header__sub">{subtitle}</p> : null}
      </header>
      {error ? <div className="page-error">{error}</div> : null}
      {children}
    </div>
  )
}
