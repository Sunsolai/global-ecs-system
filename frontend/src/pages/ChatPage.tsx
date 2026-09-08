// 聊天主页面：组合会话栏、消息区、输入框、时间线与 tool_trace

import { useCallback, useEffect, useRef, useState } from 'react'
import { AgentTimeline } from '../components/AgentTimeline'
import { ChatInput } from '../components/ChatInput'
import { MessageList } from '../components/MessageList'
import { SessionBar } from '../components/SessionBar'
import { ToolTracePanel } from '../components/ToolTracePanel'
import { useAuth } from '../contexts/AuthContext'
import { useI18n } from '../contexts/I18nContext'
import { useChat } from '../hooks/useChat'
import { useIndustry } from '../hooks/useIndustry'

export function ChatPage() {
  const { userId, token } = useAuth()
  const { locale, currency } = useI18n()
  const { ui: industryUi } = useIndustry()
  const [sessionId, setSessionId] = useState<string | null>(null)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  const {
    messages,
    timeline,
    toolTrace,
    agentStatus,
    loading,
    error,
    connectionStatus,
    sendMessage,
    clearError,
    newSession,
  } = useChat({
    userId,
    sessionId,
    token,
    locale,
    currency,
    onSessionId: (id) => setSessionId(id || null),
  })

  const handleNewSession = useCallback(() => {
    newSession()
    setSessionId(null)
  }, [newSession])

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      const target = (e.target as HTMLElement).closest('[data-hint]')
      if (target?.textContent) sendMessage(target.textContent)
    }
    document.addEventListener('click', handler)
    return () => document.removeEventListener('click', handler)
  }, [sendMessage])

  return (
    <div className="app-shell app-shell--chat">
      <SessionBar
        userId={userId}
        sessionId={sessionId}
        brandName={industryUi.brand_name}
        onNewSession={handleNewSession}
      />

      {error && (
        <div className="error-banner" role="alert">
          <span>{error}</span>
          <button type="button" onClick={clearError} aria-label="关闭">×</button>
        </div>
      )}

      <div className="app-layout app-layout--chat">
        <main className="chat-main">
          <MessageList messages={messages} loading={loading} industryUi={industryUi} />
          <div ref={messagesEndRef} />
          <ChatInput onSend={sendMessage} loading={loading} />
        </main>
        <div className="chat-sidepanels">
          <ToolTracePanel traces={toolTrace} />
          <AgentTimeline
            events={timeline}
            agentStatus={agentStatus}
            connectionStatus={connectionStatus}
          />
        </div>
      </div>
    </div>
  )
}
