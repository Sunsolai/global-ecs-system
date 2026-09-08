// 从 react 导入 useState 及表单、键盘事件类型
import { useState, type FormEvent, type KeyboardEvent } from 'react'

// ChatInput 组件的 props 类型
interface ChatInputProps {
  onSend: (text: string) => void // 发送消息回调，传入 trim 后的文本
  loading: boolean // 是否正在等待助手回复
  disabled?: boolean // 可选：是否禁用输入
}

// 底部聊天输入框：支持 Enter 发送、Shift+Enter 换行
export function ChatInput({ onSend, loading, disabled }: ChatInputProps) {
  // 本地状态：输入框当前文本
  const [text, setText] = useState('')

  // 提交逻辑：校验后调用 onSend 并清空输入
  const submit = () => {
    const trimmed = text.trim() // 去除首尾空白
    if (!trimmed || loading || disabled) return // 空内容、加载中或禁用时忽略
    onSend(trimmed) // 通知父组件发送消息
    setText('') // 清空输入框
  }

  // 表单 submit 事件处理（点击发送按钮时触发）
  const handleSubmit = (e: FormEvent) => {
    e.preventDefault() // 阻止页面默认刷新
    submit() // 执行发送逻辑
  }

  // 键盘事件：Enter 发送，Shift+Enter 保留换行
  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) { // 单独按 Enter
      e.preventDefault() // 阻止默认换行
      submit() // 触发发送
    }
  }

  return (
    // 聊天输入表单
    <form className="chat-input" onSubmit={handleSubmit}>
      {/* 多行文本输入区 */}
      <textarea
        className="chat-input__field" // 样式类名
        value={text} // 受控绑定当前文本
        onChange={(e) => setText(e.target.value)} // 同步输入到 state
        onKeyDown={handleKeyDown} // 处理快捷键
        placeholder="描述你的购物需求… (Enter 发送，Shift+Enter 换行)" // 占位提示
        rows={2} // 默认显示两行高度
        disabled={loading || disabled} // 加载或禁用时不可编辑
      />
      {/* 发送按钮 */}
      <button
        type="submit" // 触发表单 submit
        className="chat-input__send" // 样式类名
        disabled={!text.trim() || loading || disabled} // 无内容、加载或禁用时不可点击
      >
        {/* 加载中显示「处理中」，否则显示「发送」 */}
        {loading ? '处理中' : '发送'}
      </button>
    </form>
  )
}
