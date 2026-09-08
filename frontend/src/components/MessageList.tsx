// 导入聊天消息类型
import type { ChatMessage } from '../types/agui'
// 行业 UI 类型
import type { IndustryUi } from '../types/industry'
// 导入商品卡片网格组件
import { ProductCardGrid } from './ProductCard'

// MessageList 组件 props
interface MessageListProps {
  messages: ChatMessage[] // 要渲染的消息列表
  loading: boolean // 助手是否正在生成回复（用于打字动画）
  industryUi?: IndustryUi // 行业 UI 配置（欢迎页与快捷问题）
}

// 聊天消息列表：空态欢迎页或消息气泡列表
export function MessageList({ messages, loading, industryUi }: MessageListProps) {
  const title = industryUi?.welcome_title ?? 'Agent Concierge'
  const subtitle = industryUi?.welcome_message ?? ''
  const hints = industryUi?.quick_questions ?? []
  const avatar = industryUi?.assistant_avatar ?? 'G'

  // 无消息时展示欢迎引导页
  if (messages.length === 0) {
    return (
      // 空列表容器，带 empty 修饰类
      <div className="message-list message-list--empty">
        {/* 欢迎区域 */}
        <div className="welcome">
          {/* 产品标题 */}
          <h2>{title}</h2>
          {/* 产品简介 */}
          {subtitle ? <p>{subtitle}</p> : null}
          {/* 快捷提示按钮区 */}
          <div className="welcome__hints">
            {hints.map((hint) => (
              // 点击后通过 data-hint 委托发送预设问题
              <button key={hint} type="button" className="welcome__hint" data-hint>
                {hint}
              </button>
            ))}
          </div>
        </div>
      </div>
    )
  }

  // 有消息时渲染消息列表
  return (
    <div className="message-list">
      {messages.map((msg) => (
        // 单条消息：key 为消息 id，role 决定样式类 user/assistant
        <div key={msg.id} className={`message message--${msg.role}`}>
          {/* 头像：用户显示「你」，助手显示行业配置字母 */}
          <div className="message__avatar">{msg.role === 'user' ? '你' : avatar}</div>
          {/* 消息气泡内容区 */}
          <div className="message__bubble">
            {/* 有文本则显示段落；助手且无内容且 loading 则显示打字动画 */}
            {msg.content ? (
              <p className="message__text">{msg.content}</p>
            ) : msg.role === 'assistant' && loading ? (
              // 三个 span 组成跳动圆点动画
              <div className="message__typing">
                <span /><span /><span />
              </div>
            ) : null}
            {/* 有商品卡片时在气泡内嵌网格 */}
            {msg.productCards && msg.productCards.length > 0 && (
              <ProductCardGrid cards={msg.productCards} />
            )}
          </div>
        </div>
      ))}
    </div>
  )
}
