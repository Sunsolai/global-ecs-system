// 从 react 导入 hooks 与类型
import { useCallback, useEffect, useRef, useState } from 'react'
// 导入 AGUI 与聊天相关类型定义
import type {
  AGUIEvent,
  ChatMessage,
  ChatResponse,
  ConnectionStatus,
  ProductCardData,
  TimelineEvent,
  ToolTraceEntry,
} from '../types/agui'
import { apiFetch, wsUrl } from '../lib/api'

// useChat Hook 的配置项
export interface UseChatOptions {
  userId: string // 用户 ID（展示用，身份以 JWT 为准）
  sessionId: string | null // 外部传入的会话 ID
  token?: string | null // JWT
  locale?: string
  currency?: string
  onSessionId?: (id: string) => void // 会话 ID 变更时通知父组件
}

// useChat Hook 的返回值类型
export interface UseChatReturn {
  messages: ChatMessage[] // 聊天消息
  timeline: TimelineEvent[] // 时间线事件
  toolTrace: ToolTraceEntry[] // 最近一次 HTTP 响应的 tool_trace
  agentStatus: string | null // Agent 实时状态
  loading: boolean // 是否 loading
  error: string | null // 错误信息
  connectionStatus: ConnectionStatus // WS 连接状态
  sendMessage: (text: string) => Promise<void> // 发送消息
  clearError: () => void // 清除错误
  newSession: () => void // 新会话
}

// 将 AGUI 事件格式化为时间线展示用的 label 与 detail
function formatTimelineLabel(event: AGUIEvent): { label: string; detail?: string } {
  switch (event.type) {
    case 'agent_status': {
      const agent = String(event.data.agent ?? 'agent')
      const status = String(event.data.status ?? '')
      return { label: `${agent} · ${status}`, detail: status }
    }
    case 'product_card':
      return {
        label: '商品卡片',
        detail: `${(event.data.cards as ProductCardData[] | undefined)?.length ?? 0} 件商品`,
      }
    case 'reply_stream':
      return { label: '回复流', detail: 'text_delta' }
    case 'done':
      return { label: '完成', detail: JSON.stringify(event.data).slice(0, 80) }
    case 'error':
      return { label: '错误', detail: String(event.data.message ?? 'unknown') }
    case 'tool_call':
      return { label: `工具 · ${String(event.data.name ?? event.event)}`, detail: String(event.data.status ?? '') }
    default:
      return { label: event.event, detail: event.type }
  }
}

// 聊天核心 Hook：HTTP 发消息 + WebSocket 收 AGUI 流式事件
export function useChat({
  sessionId,
  token,
  locale,
  currency,
  onSessionId,
}: UseChatOptions): UseChatReturn {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [timeline, setTimeline] = useState<TimelineEvent[]>([])
  const [toolTrace, setToolTrace] = useState<ToolTraceEntry[]>([])
  const [agentStatus, setAgentStatus] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [connectionStatus, setConnectionStatus] = useState<ConnectionStatus>('idle')
  const [activeSessionId, setActiveSessionId] = useState<string | null>(sessionId)

  const wsRef = useRef<WebSocket | null>(null)
  const reconnectTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const reconnectAttempts = useRef(0)
  const pendingAssistantId = useRef<string | null>(null)

  const apiOpts = { token, locale, currency }

  useEffect(() => {
    setActiveSessionId(sessionId)
  }, [sessionId])

  const pushTimeline = useCallback((event: AGUIEvent) => {
    const { label, detail } = formatTimelineLabel(event)
    setTimeline((prev) => [
      ...prev,
      {
        id: event.event_id,
        type: event.type,
        event: event.event,
        timestamp: event.timestamp * 1000,
        label,
        detail,
      },
    ])
  }, [])

  const handleAguiEvent = useCallback(
    (event: AGUIEvent) => {
      pushTimeline(event)

      if (event.type === 'agent_status') {
        const agent = String(event.data.agent ?? '')
        const status = String(event.data.status ?? '')
        setAgentStatus(`${agent}: ${status}`)
      }

      if (event.type === 'reply_stream' && event.event === 'text_delta') {
        const delta = String(event.data.delta ?? '')
        const msgId = pendingAssistantId.current
        if (!msgId) return
        setMessages((prev) =>
          prev.map((m) => (m.id === msgId ? { ...m, content: m.content + delta } : m)),
        )
      }

      if (event.type === 'product_card' && event.event === 'render') {
        const cards = (event.data.cards as ProductCardData[]) ?? []
        const msgId = pendingAssistantId.current
        if (!msgId) return
        setMessages((prev) =>
          prev.map((m) => (m.id === msgId ? { ...m, productCards: cards } : m)),
        )
      }

      if (event.type === 'done') {
        setAgentStatus(null)
        setLoading(false)
      }

      if (event.type === 'error') {
        setError(String(event.data.message ?? 'Agent error'))
        setLoading(false)
      }
    },
    [pushTimeline],
  )

  const connectWs = useCallback(
    (sid: string) => {
      if (wsRef.current) {
        wsRef.current.close()
        wsRef.current = null
      }

      setConnectionStatus('connecting')
      const ws = new WebSocket(wsUrl(sid, token))

      ws.onopen = () => {
        setConnectionStatus('connected')
        reconnectAttempts.current = 0
      }

      ws.onmessage = (ev) => {
        try {
          const parsed = JSON.parse(ev.data as string) as AGUIEvent
          handleAguiEvent(parsed)
        } catch {
          /* ignore */
        }
      }

      ws.onerror = () => setConnectionStatus('error')

      ws.onclose = () => {
        setConnectionStatus('disconnected')
        wsRef.current = null
        if (reconnectAttempts.current < 5) {
          const delay = Math.min(1000 * 2 ** reconnectAttempts.current, 10000)
          reconnectAttempts.current += 1
          reconnectTimer.current = setTimeout(() => connectWs(sid), delay)
        }
      }

      wsRef.current = ws
    },
    [handleAguiEvent, token],
  )

  useEffect(() => {
    if (!activeSessionId) {
      setConnectionStatus('idle')
      return
    }
    connectWs(activeSessionId)
    return () => {
      if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
      wsRef.current?.close()
      wsRef.current = null
    }
  }, [activeSessionId, connectWs])

  const sendMessage = useCallback(
    async (text: string) => {
      const trimmed = text.trim()
      if (!trimmed || loading) return

      setError(null)
      setLoading(true)
      setToolTrace([])

      const userMsg: ChatMessage = {
        id: crypto.randomUUID(),
        role: 'user',
        content: trimmed,
        timestamp: Date.now(),
      }
      const assistantId = crypto.randomUUID()
      pendingAssistantId.current = assistantId

      const assistantMsg: ChatMessage = {
        id: assistantId,
        role: 'assistant',
        content: '',
        timestamp: Date.now(),
      }

      setMessages((prev) => [...prev, userMsg, assistantMsg])
      setAgentStatus('main: thinking')

      let sid = activeSessionId
      if (!sid) {
        sid = crypto.randomUUID()
        setActiveSessionId(sid)
        onSessionId?.(sid)
        connectWs(sid)
        await new Promise((r) => setTimeout(r, 300))
      }

      try {
        const data = await apiFetch<ChatResponse>(
          '/chat',
          {
            method: 'POST',
            body: JSON.stringify({ message: trimmed, session_id: sid }),
          },
          apiOpts,
        )

        if (data.session_id && data.session_id !== sid) {
          setActiveSessionId(data.session_id)
          onSessionId?.(data.session_id)
        }

        setToolTrace(
          (data.tool_trace ?? []).map((t) => ({
            tool: t.tool,
            status: t.status,
            detail: typeof (t as { detail?: string }).detail === 'string'
              ? (t as { detail?: string }).detail
              : undefined,
          })),
        )

        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? {
                  ...m,
                  content: data.answer,
                  productCards: data.product_cards?.length ? data.product_cards : m.productCards,
                }
              : m,
          ),
        )
      } catch (err) {
        const msg = err instanceof Error ? err.message : '发送失败'
        setError(msg)
        setMessages((prev) => prev.filter((m) => m.id !== assistantId))
      } finally {
        setLoading(false)
        setAgentStatus(null)
        pendingAssistantId.current = null
      }
    },
    [activeSessionId, apiOpts, connectWs, loading, onSessionId],
  )

  const newSession = useCallback(() => {
    if (reconnectTimer.current) clearTimeout(reconnectTimer.current)
    wsRef.current?.close()
    wsRef.current = null
    setActiveSessionId(null)
    setMessages([])
    setTimeline([])
    setToolTrace([])
    setAgentStatus(null)
    setError(null)
    setConnectionStatus('idle')
    onSessionId?.('')
  }, [onSessionId])

  return {
    messages,
    timeline,
    toolTrace,
    agentStatus,
    loading,
    error,
    connectionStatus,
    sendMessage,
    clearError: () => setError(null),
    newSession,
  }
}
