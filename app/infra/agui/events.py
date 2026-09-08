"""AGUI 事件协议."""



from dataclasses import asdict, dataclass, field  # 导入数据类工具

from enum import Enum  # 导入枚举基类

from typing import Any  # 导入任意类型注解

import time  # 导入时间模块

import uuid  # 导入 UUID 生成模块





# AGUI 事件类型枚举

class AGUIEventType(str, Enum):

    REPLY_STREAM = "reply_stream"  # 流式回复

    TOOL_CALL = "tool_call"  # 工具调用

    PRODUCT_CARD = "product_card"  # 商品卡片

    AGENT_STATUS = "agent_status"  # Agent 状态更新

    ERROR = "error"  # 错误事件

    DONE = "done"  # 完成事件





# AGUI 统一事件数据结构

@dataclass

class AGUIEvent:

    type: AGUIEventType  # 事件类型

    event: str  # 事件子类型名称

    session_id: str  # 关联会话 ID

    data: dict[str, Any] = field(default_factory=dict)  # 事件负载数据

    event_id: str = field(default_factory=lambda: uuid.uuid4().hex[:12])  # 事件唯一 ID

    timestamp: float = field(default_factory=time.time)  # 事件时间戳



    # 序列化为字典，便于 WebSocket 推送

    def to_dict(self) -> dict:

        return {

            "type": self.type.value,  # 事件类型字符串

            "event": self.event,  # 子事件名

            "session_id": self.session_id,  # 会话 ID

            "event_id": self.event_id,  # 事件 ID

            "timestamp": self.timestamp,  # 时间戳

            "data": self.data,  # 负载

        }





# 构造流式文本增量事件

def text_delta(session_id: str, delta: str) -> AGUIEvent:

    return AGUIEvent(AGUIEventType.REPLY_STREAM, "text_delta", session_id, {"delta": delta})





# 构造商品卡片渲染事件

def product_cards(session_id: str, cards: list[dict]) -> AGUIEvent:

    return AGUIEvent(AGUIEventType.PRODUCT_CARD, "render", session_id, {"cards": cards})





# 构造 Agent 状态更新事件

def agent_status(session_id: str, agent: str, status: str) -> AGUIEvent:

    return AGUIEvent(AGUIEventType.AGENT_STATUS, "update", session_id, {"agent": agent, "status": status})





# 构造工具调用事件（AGUI 真实 emit）

def tool_call(

    session_id: str,

    tool: str,

    args: dict,

    status: str,

    duration_ms: float,

    agent: str = "",

) -> AGUIEvent:

    return AGUIEvent(

        AGUIEventType.TOOL_CALL,

        "invoke",

        session_id,

        {

            "tool": tool,

            "args": args,

            "status": status,

            "duration_ms": duration_ms,

            "agent": agent,

        },

    )





# 构造错误事件

def error_event(session_id: str, message: str, code: str = "agent_error", details: dict | None = None) -> AGUIEvent:

    return AGUIEvent(

        AGUIEventType.ERROR,

        code,

        session_id,

        {"message": message, "details": details or {}},

    )





# 构造对话完成事件

def done(session_id: str, metadata: dict | None = None) -> AGUIEvent:

    return AGUIEvent(AGUIEventType.DONE, "complete", session_id, metadata or {})


