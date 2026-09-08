"""领域层 - 会话与购物上下文."""



from dataclasses import dataclass, field  # 导入数据类及字段工厂

from typing import Any  # 导入任意类型注解





# TradeAgent 注入的买家身份上下文

@dataclass

class ShoppingContext:

    """TradeAgent 注入的买家身份上下文."""



    user_id: str  # 用户唯一标识

    session_id: str  # 会话唯一标识

    buyer_name: str = "guest"  # 买家显示名称，默认访客

    shipping_country: str = "US"  # 收货国家代码，默认美国

    preferences_summary: str = ""  # 用户偏好摘要文本





# 会话状态，维护消息历史与压缩摘要

@dataclass

class SessionState:

    session_id: str  # 会话唯一标识

    user_id: str  # 所属用户标识

    messages: list[dict[str, str]] = field(default_factory=list)  # 对话消息列表

    facts: dict[str, Any] = field(default_factory=dict)  # 会话事实缓存

    compressed_summary: str = ""  # 历史消息压缩摘要

    token_estimate: int = 0  # 估算的 token 总量



    # 追加一条对话消息并更新 token 估算

    def add_message(self, role: str, content: str) -> None:

        self.messages.append({"role": role, "content": content})  # 追加消息字典

        self.token_estimate += max(1, len(content) // 2)  # 按字符数粗略估算 token



    # 返回最近 limit 条消息

    def recent_messages(self, limit: int = 20) -> list[dict[str, str]]:

        return self.messages[-limit:]  # 切片取尾部消息


