// AGUI 协议支持的事件类型联合类型
export type AGUIEventType =
  | 'reply_stream' // 助手回复文本流式增量
  | 'tool_call' // 工具调用事件
  | 'product_card' // 商品卡片渲染事件
  | 'agent_status' // Agent 运行状态变更
  | 'error' // 错误事件
  | 'done' // 本轮处理完成

// 后端通过 WebSocket 推送的 AGUI 事件结构
export interface AGUIEvent {
  type: AGUIEventType // 事件大类
  event: string // 事件子类型名称（如 text_delta、render）
  session_id: string // 所属会话 ID
  event_id: string // 事件唯一标识
  timestamp: number // Unix 时间戳（秒）
  data: Record<string, unknown> // 事件载荷，键值对形式
}

// 商品卡片展示所需的数据结构
export interface ProductCardData {
  id?: string // 可选商品 ID
  title: string // 商品标题
  price: number // 价格数值
  currency?: string // 货币代码，如 CNY、USD
  category?: string // 商品分类
  materials?: string[] // 材质列表
  tags?: string[] // 标签列表
  description?: string // 商品描述
  rating?: number // 评分
  platform?: string // 来源平台，如 amazon、shopee
}

// 聊天界面中的一条消息
export interface ChatMessage {
  id: string // 消息唯一 ID
  role: 'user' | 'assistant' // 发送者角色：用户或助手
  content: string // 消息文本内容
  productCards?: ProductCardData[] // 可选附带的商品卡片列表
  timestamp: number // 消息创建时间（毫秒）
}

// 时间线面板中展示的单条 Agent 事件摘要
export interface TimelineEvent {
  id: string // 对应 AGUI event_id
  type: AGUIEventType // 事件类型
  event: string // 原始 event 字段
  timestamp: number // 展示用时间戳（毫秒）
  label: string // 简短中文标签
  detail?: string // 可选详细说明
}

// POST /chat 接口的工具调用轨迹项
export interface ToolTraceEntry {
  tool: string
  status: string
  detail?: string
}

// POST /chat 接口的 JSON 响应体
export interface ChatResponse {
  session_id: string // 会话 ID（可能与请求不同）
  answer: string // 助手完整回复文本
  iterations: number // Agent 迭代轮次
  product_cards: ProductCardData[] // 返回的商品卡片
  tool_trace: ToolTraceEntry[] // 工具调用轨迹
  metadata: Record<string, unknown> // 附加元数据
}

// WebSocket 连接状态
export type ConnectionStatus = 'idle' | 'connecting' | 'connected' | 'disconnected' | 'error'
