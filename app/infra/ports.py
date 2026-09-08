"""平台内核 - 通用技术出站端口（供各上下文依赖抽象而非实现）."""



from typing import Any, Protocol, runtime_checkable  # 导入协议类型与运行时检查装饰器





# 缓存端口：语义缓存与检索结果缓存的统一抽象

@runtime_checkable

class CachePort(Protocol):

    """缓存端口：语义缓存与检索结果缓存的统一抽象."""



    # 按键读取缓存值，未命中返回 None

    async def get(self, key: str) -> Any | None: ...



    # 写入缓存值并应用后端默认 TTL

    async def set(self, key: str, value: Any) -> None: ...





# LLM 端口：屏蔽具体供应商的对话补全抽象

@runtime_checkable

class LLMPort(Protocol):

    """LLM 端口：屏蔽具体供应商的对话补全抽象."""



    mode: str  # 运行模式标识：live 或 mock



    # 发起一次对话补全，可选传入 Function Calling 工具 schema

    async def chat(

        self,

        messages: list[dict[str, str]],

        *,

        tools: list[dict[str, Any]] | None = None,

        temperature: float = 0.2,

    ) -> dict[str, Any]: ...





# 追踪端口：结构化事件落盘抽象

@runtime_checkable

class TracePort(Protocol):

    """追踪端口：结构化事件落盘抽象."""



    # 记录一条追踪事件

    def log(self, event: Any) -> None: ...
