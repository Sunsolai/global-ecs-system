"""会话注册表 - 内存缓存 + 仓储回源恢复."""



from app.contexts.advisory.domain.ports import SessionRepository  # 导入会话仓储端口

from app.contexts.advisory.domain.session import SessionState  # 导入会话状态领域模型

from app.infra.context import RequestContext  # 导入请求上下文





# 会话注册表：优先命中内存，未命中时从仓储恢复，支撑进程重启后的多轮对话延续

class SessionRegistry:

    """会话注册表：优先命中内存，未命中时从仓储恢复，支撑进程重启后的多轮对话延续."""



    # 注入会话仓储端口并初始化内存缓存

    def __init__(self, sessions: SessionRepository | None = None) -> None:

        self._sessions: dict[tuple[str, str], SessionState] = {}  # (租户, 会话) -> 会话状态

        self._repo = sessions  # 会话仓储端口，为 None 时退化为纯内存



    # 获取会话状态：内存未命中则回源仓储，仍无则新建

    async def get(self, ctx: RequestContext) -> SessionState:

        key = (ctx.tenant_id, ctx.session_id)  # 按租户与会话组成隔离键

        if key in self._sessions:  # 内存命中直接返回

            return self._sessions[key]



        state = SessionState(session_id=ctx.session_id, user_id=ctx.user_id)  # 先构造空会话状态

        if self._repo is not None:  # 配置了仓储时尝试回源恢复

            restored = await self._repo.load_session(ctx.tenant_id, ctx.session_id)  # 从仓储加载历史

            if restored is not None:  # 存在历史记录时填充

                messages, summary = restored  # 解包消息列表与压缩摘要

                state.messages = messages  # 恢复历史消息

                state.compressed_summary = summary  # 恢复压缩摘要

                state.token_estimate = sum(max(1, len(m.get("content", "")) // 2) for m in messages)  # 重算 token 估计



        self._sessions[key] = state  # 写入内存缓存

        return state  # 返回会话状态



    # 从内存缓存中驱逐指定会话（仓储记录保留）

    def evict(self, ctx: RequestContext) -> None:

        self._sessions.pop((ctx.tenant_id, ctx.session_id), None)  # 存在则移除，不存在忽略
