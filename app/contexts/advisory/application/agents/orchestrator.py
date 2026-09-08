"""Orchestrator - Supervisor-Worker 编排."""





import time  # 导入时间模块



from typing import AsyncIterator  # 导入异步迭代器类型



from app.contexts.advisory.application.agents.main_agent import MainAgent  # 导入主 Agent

from app.infra.agentcore.loop import AgentResult  # 导入 Agent 执行结果类型

from app.infra.agui.emitter import AGUIEmitter  # 导入 AGUI 发射器

from app.infra.agui.events import AGUIEvent  # 导入 AGUI 事件

from app.infra.context import RequestContext, use_context  # 导入请求上下文与绑定辅助

from app.infra.observability.logger import TraceEvent, TraceLogger  # 导入追踪组件

from app.infra.observability.metrics import MetricsCollector  # 导入指标收集器





# 编排器：绑定请求上下文后将请求委托给主 Agent 处理

class Orchestrator:

    # 注入主 Agent、追踪与指标

    def __init__(

        self,

        main_agent: MainAgent,

        *,

        trace: TraceLogger | None = None,

        metrics: MetricsCollector | None = None,

    ) -> None:

        self.main_agent = main_agent  # 保存主 Agent 引用

        self.trace = trace  # 可选追踪日志器

        self.metrics = metrics  # 可选指标收集器



    # 运行一次对话：在请求上下文作用域内委托主 Agent 执行

    async def run(self, ctx: RequestContext, message: str) -> AgentResult:

        started = time.monotonic()  # 请求起始时间

        if self.trace:  # 记录请求开始

            self.trace.log(TraceEvent(ctx.session_id, "request.start", {"message_len": len(message)}))

        with use_context(ctx):  # 绑定上下文，供下游工具读取租户与身份

            try:

                result = await self.main_agent.handle(ctx, message)  # 委托主 Agent 处理

            except Exception:

                if self.metrics:  # 失败计数

                    self.metrics.inc("request.total", labels={"status": "error"})

                if self.trace:  # 记录请求失败

                    self.trace.log(TraceEvent(ctx.session_id, "request.error", {}))

                raise

        elapsed = time.monotonic() - started  # 请求耗时

        if self.metrics:  # 记录请求指标

            self.metrics.inc("request.total", labels={"status": result.status})

            self.metrics.observe("request.latency", elapsed)

        if self.trace:  # 记录请求结束

            self.trace.log(

                TraceEvent(

                    ctx.session_id,

                    "request.end",

                    {"status": result.status, "iterations": result.iterations, "duration_ms": round(elapsed * 1000, 2)},

                )

            )

        return result  # 返回 Agent 结果





    # 流式运行：绑定上下文后委托主 Agent 产出 AGUI 事件流

    async def run_stream(

        self,

        ctx: RequestContext,

        message: str,

        emitter: AGUIEmitter,

    ) -> AsyncIterator[AGUIEvent]:

        started = time.monotonic()  # 请求起始时间

        if self.trace:

            self.trace.log(TraceEvent(ctx.session_id, "request.start", {"message_len": len(message), "stream": True}))

        with use_context(ctx):

            try:

                async for event in self.main_agent.handle_stream(ctx, message, emitter):

                    yield event

            except Exception as exc:

                if self.metrics:

                    self.metrics.inc("request.total", labels={"status": "error"})

                if self.trace:

                    self.trace.log(TraceEvent(ctx.session_id, "request.error", {"stream": True}))

                await emitter.emit_error(str(exc), code="request_error")

                raise

        elapsed = time.monotonic() - started

        if self.trace:

            self.trace.log(

                TraceEvent(

                    ctx.session_id,

                    "request.end",

                    {"stream": True, "duration_ms": round(elapsed * 1000, 2)},

                )

            )

