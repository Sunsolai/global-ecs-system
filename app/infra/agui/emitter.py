"""AGUI 事件发射器：WebSocket + 事件总线双通道."""



from typing import Any  # 导入类型注解



from app.config import settings  # 导入全局配置

from app.infra.agui.events import AGUIEvent  # 导入 AGUI 事件

from app.infra.agui.manager import ConnectionManager  # 导入 WS 连接管理器

from app.infra.messaging.event_bus import EventBus  # 导入事件总线





# 将会话级 AGUI 事件推送到 WS 客户端并写入 Stream 总线

class AGUIEmitter:

    # 绑定租户、会话、WS 管理器与可选事件总线

    def __init__(

        self,

        tenant_id: str,  # 租户 ID

        session_id: str,  # 会话 ID

        ws_manager: ConnectionManager,  # WebSocket 管理器

        event_bus: EventBus | None = None,  # 可选 Redis Stream 总线

    ) -> None:

        self.tenant_id = tenant_id  # 保存租户

        self.session_id = session_id  # 保存会话

        self.ws_manager = ws_manager  # 保存 WS 管理器

        self.event_bus = event_bus  # 保存事件总线



    # 发布任意 AGUI 事件

    async def emit(self, event: AGUIEvent) -> None:

        await self.ws_manager.emit(self.tenant_id, self.session_id, event)  # 推送到 WS

        if self.event_bus:  # 配置了事件总线

            await self.event_bus.publish(

                settings.event_stream_key,

                {

                    "tenant_id": self.tenant_id,

                    "session_id": self.session_id,

                    "event": event.to_dict(),

                },

            )



    # 发布工具调用事件

    async def emit_tool_call(

        self,

        tool: str,

        args: dict,

        status: str,

        duration_ms: float,

        agent: str = "",

    ) -> None:

        from app.infra.agui.events import tool_call  # 延迟导入避免循环



        await self.emit(tool_call(self.session_id, tool, args, status, duration_ms, agent=agent))



    # 发布错误事件

    async def emit_error(self, message: str, code: str = "agent_error", details: dict | None = None) -> None:

        from app.infra.agui.events import error_event  # 延迟导入



        await self.emit(error_event(self.session_id, message, code=code, details=details))
