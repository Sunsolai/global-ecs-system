"""WebSocket ConnectionManager + AGUI 推送."""





import json  # 导入 JSON 序列化模块

from typing import Any  # 导入任意类型注解



from fastapi import WebSocket  # 导入 FastAPI WebSocket 类型



from app.infra.agui.events import AGUIEvent  # 导入 AGUI 事件类型





# WebSocket 连接管理器，按 tenant_id:session_id 分组推送事件（租户隔离）

class ConnectionManager:

    # 初始化空连接字典

    def __init__(self) -> None:

        self._connections: dict[str, list[WebSocket]] = {}  # 复合键 -> WebSocket 列表



    # 生成租户隔离的连接键

    @staticmethod

    def channel_key(tenant_id: str, session_id: str) -> str:

        return f"{tenant_id}:{session_id}"  # 租户与会话组成唯一通道



    # 接受 WebSocket 连接并注册到指定租户会话通道

    async def connect(self, tenant_id: str, session_id: str, ws: WebSocket) -> None:

        await ws.accept()  # 完成 WebSocket 握手

        key = self.channel_key(tenant_id, session_id)  # 租户隔离键

        self._connections.setdefault(key, []).append(ws)  # 追加到通道连接列表



    # 从通道连接列表中移除指定 WebSocket

    def disconnect(self, tenant_id: str, session_id: str, ws: WebSocket) -> None:

        key = self.channel_key(tenant_id, session_id)  # 租户隔离键

        conns = self._connections.get(key, [])  # 获取通道连接列表

        if ws in conns:  # 连接存在时

            conns.remove(ws)  # 移除连接



    # 向租户会话通道全部连接推送 AGUI 事件

    async def emit(self, tenant_id: str, session_id: str, event: AGUIEvent) -> None:

        key = self.channel_key(tenant_id, session_id)  # 租户隔离键

        payload = json.dumps(event.to_dict(), ensure_ascii=False)  # 序列化事件为 JSON 字符串

        for ws in self._connections.get(key, []):  # 遍历通道下所有连接

            try:

                await ws.send_text(payload)  # 发送文本消息

            except Exception:

                pass  # 发送失败时静默忽略



    # 向租户会话通道全部连接推送原始字典数据

    async def emit_raw(self, tenant_id: str, session_id: str, data: dict[str, Any]) -> None:

        key = self.channel_key(tenant_id, session_id)  # 租户隔离键

        payload = json.dumps(data, ensure_ascii=False)  # 序列化字典为 JSON

        for ws in self._connections.get(key, []):  # 遍历连接

            try:

                await ws.send_text(payload)  # 发送文本

            except Exception:

                pass  # 失败时忽略

