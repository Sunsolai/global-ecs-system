"""AgentLoop - ReAct 执行循环."""



import asyncio  # 导入异步 IO 模块

import json  # 导入 JSON 解析模块

import time  # 导入时间模块

from dataclasses import dataclass, field  # 导入数据类及字段工厂

from typing import Any, AsyncIterator, Callable, Awaitable  # 导入类型注解



from app.config import settings  # 导入全局配置

from app.infra.agui.emitter import AGUIEmitter  # 导入 AGUI 发射器

from app.infra.agui.events import AGUIEvent, done, text_delta  # 导入 AGUI 事件工厂

from app.infra.context import current_context  # 导入当前请求上下文

from app.infra.governance.exceptions import OperationTimeout  # 导入治理超时异常

from app.infra.governance.hub import GovernanceHub  # 导入工程治理门面

from app.infra.memory.compressor import ContextCompressor  # 导入上下文压缩器

from app.infra.llm.client import LLMClient  # 导入 LLM 客户端

from app.infra.observability.logger import TraceEvent, TraceLogger  # 导入追踪事件与日志器

from app.infra.observability.metrics import MetricsCollector  # 导入指标收集器





# Agent 单次执行的结果数据结构

@dataclass

class AgentResult:

    answer: str  # 最终回答文本

    tool_trace: list[dict[str, Any]] = field(default_factory=list)  # 工具调用轨迹

    product_cards: list[dict] = field(default_factory=list)  # 检索到的商品卡片

    iterations: int = 0  # 实际迭代次数

    status: str = "completed"  # 执行状态：completed / max_iterations 等

    metadata: dict[str, Any] = field(default_factory=dict)  # 附加元数据





ToolHandler = Callable[..., Awaitable[Any]]  # 工具处理函数类型别名





# ReAct 风格 Agent 循环：LLM 推理 + 工具调用

class AgentLoop:

    # 初始化 LLM、工具表、追踪、系统 Prompt 等

    def __init__(

        self,

        llm: LLMClient,  # LLM 客户端

        tools: dict[str, tuple[dict, ToolHandler]],  # 工具名 -> (schema, handler)

        trace: TraceLogger,  # 追踪日志器

        system_prompt: str,  # 系统提示词

        *,

        max_iterations: int | None = None,  # 最大迭代次数，可选

        agent_name: str = "agent",  # Agent 名称，用于日志

    ) -> None:

        self.llm = llm  # 保存 LLM 客户端

        self.tools = tools  # 保存工具注册表

        self.trace = trace  # 保存追踪器

        self.system_prompt = system_prompt  # 保存系统 Prompt

        self.max_iterations = max_iterations or settings.max_iterations  # 默认使用全局配置

        self.agent_name = agent_name  # 保存 Agent 名称

        self.compressor = ContextCompressor()  # 创建上下文压缩器

        self.governance: GovernanceHub | None = getattr(llm, "governance", None)  # 复用 LLM 客户端上的治理门面

        self.metrics: MetricsCollector | None = getattr(llm, "metrics", None)  # 复用 LLM 客户端上的指标收集器



    # 按 schema 声明过滤工具入参，丢弃模型臆造的多余字段

    @staticmethod

    def _filter_args(schema: dict | None, args: dict) -> dict:

        if not schema:  # 未知工具无 schema 可比对，原样返回

            return args

        allowed = set(schema.get("parameters", {}).get("properties", {}))  # schema 声明的合法参数名集合

        return {k: v for k, v in args.items() if k in allowed}  # 仅保留合法参数



    # 将工具注册表转为 OpenAI tools 格式 schema 列表

    def _tool_schemas(self) -> list[dict]:

        return [{"type": "function", "function": schema} for schema, _ in self.tools.values()]  # 包装为 function 类型



    # 运行 ReAct 循环直到 LLM 返回最终回答或达到最大迭代

    async def run(

        self,

        *,

        session_id: str,  # 会话 ID

        user_message: str,  # 用户消息

        context: list[dict[str, str]] | None = None,  # 历史上下文消息

        extra_system: str = "",  # 追加到 system 的额外文本

        emitter: AGUIEmitter | None = None,  # 可选 AGUI 发射器

    ) -> AgentResult:

        messages: list[dict[str, str]] = [{"role": "system", "content": self.system_prompt + extra_system}]  # 初始化消息列表

        if context:  # 有历史上下文

            messages.extend(context)  # 追加历史消息

        messages.append({"role": "user", "content": user_message})  # 追加当前用户消息



        summary = ""  # 上下文压缩摘要

        tool_trace: list[dict] = []  # 工具调用轨迹

        product_cards: list[dict] = []  # 商品卡片累积

        start = time.monotonic()  # 记录开始时间



        for iteration in range(1, self.max_iterations + 1):  # ReAct 迭代

            messages, summary = self.compressor.compress(messages, summary)  # 必要时压缩上下文

            self.trace.log(TraceEvent(session_id, f"{self.agent_name}.iteration", {"i": iteration}))  # 记录迭代事件



            llm_started = time.monotonic()  # LLM 调用起始时间

            resp = await self.llm.chat(messages, tools=self._tool_schemas())  # 调用 LLM

            if self.metrics:  # 记录 Agent 维度 LLM 延迟

                self.metrics.observe(

                    "agent.llm.latency",

                    time.monotonic() - llm_started,

                    labels={"agent": self.agent_name},

                )

            if not resp.get("tool_calls"):  # 无工具调用，视为最终回答

                return AgentResult(

                    answer=resp.get("content", "").strip() or "暂时无法回复，请稍后重试。",  # 空内容时使用兜底文案

                    tool_trace=tool_trace,

                    product_cards=product_cards,

                    iterations=iteration,

                    metadata={"duration_ms": round((time.monotonic() - start) * 1000, 2), "agent": self.agent_name},  # 耗时与 Agent 名

                )



            messages.append({"role": "assistant", "content": resp.get("content") or "", "tool_calls": resp["tool_calls"]})  # 追加 assistant 工具调用消息



            for call in resp["tool_calls"]:  # 逐个执行工具调用

                name = call["function"]["name"]  # 工具名称

                try:

                    args = json.loads(call["function"]["arguments"])  # 解析 JSON 参数

                except json.JSONDecodeError:

                    args = {}  # 解析失败时使用空参数

                schema = self.tools.get(name, (None, None))[0]  # 获取工具参数 schema

                handler = self.tools.get(name, (None, None))[1]  # 获取工具处理函数

                args = self._filter_args(schema, args)  # 剔除 schema 未声明的参数，避免模型幻觉参数导致调用失败

                tool_started = time.monotonic()  # 工具调用起始时间

                try:

                    if not handler:  # 未知工具

                        result, status = {"error": "unknown tool"}, "error"

                    elif self.governance:  # 有治理门面时走统一超时封装

                        result = await self.governance.execute_tool(

                            lambda: handler(**args),

                            timeout=settings.tool_timeout,

                            operation=name,

                        )

                        status = "ok"  # 执行成功

                    else:  # 无治理时沿用原生 wait_for

                        result = await asyncio.wait_for(handler(**args), timeout=settings.tool_timeout)

                        status = "ok"  # 执行成功

                except OperationTimeout:

                    result, status = {"error": "timeout"}, "timeout"  # 治理层超时

                except asyncio.TimeoutError:

                    result, status = {"error": "timeout"}, "timeout"  # 原生超时

                except Exception as exc:

                    result, status = {"error": str(exc)}, "error"  # 其他异常



                duration_ms = round((time.monotonic() - tool_started) * 1000, 2)  # 工具耗时毫秒



                if self.metrics:  # 记录工具调用指标

                    self.metrics.inc("tool.calls.total", labels={"tool": name, "status": status, "agent": self.agent_name})

                    self.metrics.observe("tool.latency", duration_ms / 1000.0, labels={"tool": name, "agent": self.agent_name})



                self.trace.log(  # 结构化 tool_call 追踪

                    TraceEvent(

                        session_id,

                        "tool_call",

                        {

                            "agent": self.agent_name,

                            "tool": name,

                            "args": args,

                            "status": status,

                            "duration_ms": duration_ms,

                            "trace_id": current_context().trace_id,

                        },

                    )

                )



                if emitter:  # AGUI 真实 emit tool_call 事件

                    await emitter.emit_tool_call(name, args, status, duration_ms, agent=self.agent_name)



                if status == "error" and emitter:  # 工具失败时 emit error 事件

                    err_msg = result.get("error", "tool failed") if isinstance(result, dict) else str(result)

                    await emitter.emit_error(err_msg, code="tool_error", details={"tool": name, "args": args})



                if isinstance(result, dict) and result.get("products"):  # 工具返回商品列表

                    product_cards.extend(result["products"])  # 合并到卡片列表



                tool_trace.append({"tool": name, "args": args, "status": status, "duration_ms": duration_ms})  # 记录调用轨迹

                messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, ensure_ascii=False)})  # 追加 tool 结果消息



        return AgentResult(  # 达到最大迭代仍未结束

            answer="任务较复杂，已达到最大迭代次数。",

            tool_trace=tool_trace,

            product_cards=product_cards,

            iterations=self.max_iterations,

            status="max_iterations",

        )





    # 真流式 ReAct：最终回答逐 chunk 推送，工具调用实时 emit

    async def run_stream(

        self,

        *,

        session_id: str,

        user_message: str,

        context: list[dict[str, str]] | None = None,

        extra_system: str = "",

        emitter: AGUIEmitter | None = None,

    ) -> AsyncIterator[AGUIEvent]:

        messages: list[dict[str, str]] = [{"role": "system", "content": self.system_prompt + extra_system}]

        if context:

            messages.extend(context)

        messages.append({"role": "user", "content": user_message})



        summary = ""

        tool_trace: list[dict] = []

        product_cards: list[dict] = []

        start = time.monotonic()



        for iteration in range(1, self.max_iterations + 1):

            messages, summary = self.compressor.compress(messages, summary)

            self.trace.log(TraceEvent(session_id, f"{self.agent_name}.iteration", {"i": iteration}))



            llm_started = time.monotonic()

            content_parts: list[str] = []

            final_content = ""

            tool_calls = None



            async for chunk in self.llm.chat_stream(messages, tools=self._tool_schemas()):

                if chunk.get("type") == "content_delta":

                    delta = chunk.get("delta", "")

                    content_parts.append(delta)

                    evt = text_delta(session_id, delta)

                    if emitter:

                        await emitter.emit(evt)

                    yield evt

                elif chunk.get("type") == "complete":

                    final_content = chunk.get("content") or "".join(content_parts)

                    tool_calls = chunk.get("tool_calls")



            if self.metrics:

                self.metrics.observe(

                    "agent.llm.latency",

                    time.monotonic() - llm_started,

                    labels={"agent": self.agent_name},

                )



            if not tool_calls:

                answer = (final_content or "".join(content_parts)).strip() or "暂时无法回复，请稍后重试。"

                metadata = {

                    "duration_ms": round((time.monotonic() - start) * 1000, 2),

                    "agent": self.agent_name,

                    "answer": answer,

                    "iterations": iteration,

                    "tool_trace": tool_trace,

                    "product_cards": product_cards,

                    "status": "completed",

                }

                done_evt = done(session_id, metadata)

                if emitter:

                    await emitter.emit(done_evt)

                yield done_evt

                return



            messages.append({"role": "assistant", "content": final_content or "", "tool_calls": tool_calls})



            for call in tool_calls:

                name = call["function"]["name"]

                try:

                    args = json.loads(call["function"]["arguments"])

                except json.JSONDecodeError:

                    args = {}

                schema = self.tools.get(name, (None, None))[0]

                handler = self.tools.get(name, (None, None))[1]

                args = self._filter_args(schema, args)

                tool_started = time.monotonic()

                try:

                    if not handler:

                        result, status = {"error": "unknown tool"}, "error"

                    elif self.governance:

                        result = await self.governance.execute_tool(

                            lambda: handler(**args),

                            timeout=settings.tool_timeout,

                            operation=name,

                        )

                        status = "ok"

                    else:

                        result = await asyncio.wait_for(handler(**args), timeout=settings.tool_timeout)

                        status = "ok"

                except OperationTimeout:

                    result, status = {"error": "timeout"}, "timeout"

                except asyncio.TimeoutError:

                    result, status = {"error": "timeout"}, "timeout"

                except Exception as exc:

                    result, status = {"error": str(exc)}, "error"



                duration_ms = round((time.monotonic() - tool_started) * 1000, 2)



                if self.metrics:

                    self.metrics.inc("tool.calls.total", labels={"tool": name, "status": status, "agent": self.agent_name})

                    self.metrics.observe("tool.latency", duration_ms / 1000.0, labels={"tool": name, "agent": self.agent_name})



                self.trace.log(

                    TraceEvent(

                        session_id,

                        "tool_call",

                        {

                            "agent": self.agent_name,

                            "tool": name,

                            "args": args,

                            "status": status,

                            "duration_ms": duration_ms,

                            "trace_id": current_context().trace_id,

                        },

                    )

                )



                if emitter:

                    await emitter.emit_tool_call(name, args, status, duration_ms, agent=self.agent_name)

                if status == "error" and emitter:

                    err_msg = result.get("error", "tool failed") if isinstance(result, dict) else str(result)

                    await emitter.emit_error(err_msg, code="tool_error", details={"tool": name, "args": args})



                if isinstance(result, dict) and result.get("products"):

                    product_cards.extend(result["products"])



                tool_trace.append({"tool": name, "args": args, "status": status, "duration_ms": duration_ms})

                messages.append({"role": "tool", "tool_call_id": call["id"], "content": json.dumps(result, ensure_ascii=False)})



        if emitter:

            await emitter.emit_error("已达到最大迭代次数", code="max_iterations")

        yield done(

            session_id,

            {

                "status": "max_iterations",

                "answer": "任务较复杂，已达到最大迭代次数。",

                "iterations": self.max_iterations,

                "tool_trace": tool_trace,

                "product_cards": product_cards,

            },

        )


