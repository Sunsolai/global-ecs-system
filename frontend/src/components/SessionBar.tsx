// SessionBar 组件的 props 类型定义
interface SessionBarProps {
  userId: string
  sessionId: string | null
  brandName?: string
  onNewSession: () => void
}

// 顶部会话栏：展示品牌、用户 ID 输入与会话控制
export function SessionBar({ userId, sessionId, brandName = 'Globex', onNewSession }: SessionBarProps) {
  return (
    // 会话栏根容器
    <header className="session-bar">
      {/* 品牌区域：Logo 与版本徽章 */}
      <div className="session-bar__brand">
        {/* 品牌名称 */}
        <span className="session-bar__logo">{brandName}</span>
        {/* 版本号徽章 */}
        <span className="session-bar__badge">v2.0</span>
      </div>
      {/* 控制区域：用户 ID、会话 ID、新会话按钮 */}
      <div className="session-bar__controls">
        {/* 用户 ID 输入字段 */}
        <label className="session-bar__field">
          {/* 字段标签 */}
          <span>用户 ID</span>
          {/* 可编辑的用户 ID 文本框 */}
          <input type="text" value={userId} readOnly />
        </label>
        {/* 会话 ID 只读展示字段 */}
        <label className="session-bar__field session-bar__field--session">
          {/* 字段标签 */}
          <span>会话</span>
          {/* 只读：有 sessionId 则显示，否则显示「新会话」 */}
          <input type="text" value={sessionId ?? '新会话'} readOnly />
        </label>
        {/* 创建新会话按钮 */}
        <button type="button" className="session-bar__new" onClick={onNewSession}>
          新会话
        </button>
      </div>
    </header>
  )
}
