// 导入时间线事件类型
import type { TimelineEvent } from '../types/agui'

// AgentTimeline 侧边栏 props
interface AgentTimelineProps {
  events: TimelineEvent[] // AGUI 事件时间线列表
  agentStatus: string | null // 当前 Agent 实时状态文案，无则为 null
  connectionStatus: string // WebSocket 连接状态字符串
}

// 各事件类型在时间线中显示的图标
const TYPE_ICONS: Record<string, string> = {
  agent_status: '◉', // Agent 状态
  product_card: '▣', // 商品卡片
  reply_stream: '›', // 回复流
  done: '✓', // 完成
  error: '✕', // 错误
  tool_call: '⚙', // 工具调用
}

// 将毫秒时间戳格式化为中文 locale 的时:分:秒
function formatTime(ts: number): string {
  return new Date(ts).toLocaleTimeString('zh-CN', {
    hour: '2-digit', // 两位小时
    minute: '2-digit', // 两位分钟
    second: '2-digit', // 两位秒
  })
}

// 右侧 Agent 事件时间线面板
export function AgentTimeline({ events, agentStatus, connectionStatus }: AgentTimelineProps) {
  // 连接状态到中文标签的映射
  const statusLabel: Record<string, string> = {
    idle: '未连接',
    connecting: '连接中…',
    connected: '已连接',
    disconnected: '已断开',
    error: '连接错误',
  }

  return (
    // 时间线侧边栏根元素
    <aside className="timeline-panel">
      {/* 面板标题与连接状态 */}
      <div className="timeline-panel__header">
        <h2>Agent 事件</h2>
        {/* 连接状态徽章，类名随 connectionStatus 变化 */}
        <span className={`timeline-panel__conn timeline-panel__conn--${connectionStatus}`}>
          {statusLabel[connectionStatus] ?? connectionStatus} {/* 未知状态原样显示 */}
        </span>
      </div>

      {/* 有实时 Agent 状态时显示脉冲指示条 */}
      {agentStatus && (
        <div className="timeline-panel__live">
          <span className="timeline-panel__pulse" /> {/* 动画圆点 */}
          {agentStatus} {/* 状态文案 */}
        </div>
      )}

      {/* 事件列表区域 */}
      <div className="timeline-panel__list">
        {events.length === 0 ? (
          // 尚无事件时的占位提示
          <p className="timeline-panel__empty">等待 Agent 事件…</p>
        ) : (
          // 反转数组使最新事件在上方，逐条渲染
          [...events].reverse().map((ev) => (
            <div key={ev.id} className={`timeline-item timeline-item--${ev.type}`}>
              {/* 事件类型图标 */}
              <span className="timeline-item__icon">{TYPE_ICONS[ev.type] ?? '·'}</span>
              <div className="timeline-item__body">
                {/* 事件简短标签 */}
                <span className="timeline-item__label">{ev.label}</span>
                {/* 可选详细信息 */}
                {ev.detail && <span className="timeline-item__detail">{ev.detail}</span>}
                {/* 格式化后的发生时间 */}
                <time className="timeline-item__time">{formatTime(ev.timestamp)}</time>
              </div>
            </div>
          ))
        )}
      </div>
    </aside>
  )
}
