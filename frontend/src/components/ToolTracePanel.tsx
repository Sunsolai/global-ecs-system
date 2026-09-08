// 工具调用轨迹可视化

import type { ToolTraceEntry } from '../types/agui'
import { useI18n } from '../contexts/I18nContext'

interface ToolTracePanelProps {
  traces: ToolTraceEntry[]
}

export function ToolTracePanel({ traces }: ToolTracePanelProps) {
  const { t } = useI18n()

  return (
    <aside className="tool-trace-panel">
      <h3>{t('tool_trace.title')}</h3>
      {traces.length === 0 ? (
        <p className="tool-trace-panel__empty">{t('tool_trace.empty')}</p>
      ) : (
        <ol className="tool-trace-panel__list">
          {traces.map((item, idx) => (
            <li key={`${item.tool}-${idx}`} className={`tool-trace-item tool-trace-item--${item.status}`}>
              <span className="tool-trace-item__tool">{item.tool}</span>
              <span className="tool-trace-item__status">{item.status}</span>
              {item.detail && <span className="tool-trace-item__detail">{item.detail}</span>}
            </li>
          ))}
        </ol>
      )}
    </aside>
  )
}
