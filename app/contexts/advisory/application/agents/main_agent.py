"""MainAgent - CommerceConcierge 超级调度器."""



import asyncio  # 导入异步 IO

from pathlib import Path  # 导入路径处理



import yaml  # 导入 YAML 解析



from app.config import settings  # 导入全局配置

from app.contexts.advisory.application.agents.search_agent import SearchAgent  # 导入搜索子 Agent

from app.contexts.advisory.application.agents.session_registry import SessionRegistry  # 导入会话注册表

from app.contexts.advisory.application.agents.trade_agent import TradeAgent  # 导入交易子 Agent

from app.contexts.advisory.application.usecases.catalog_search import CatalogSearchUseCase  # 导入商品检索用例

from app.contexts.advisory.domain.ports import PreferenceRepository, SessionRepository  # 导入领域出站端口

from app.contexts.advisory.domain.session import ShoppingContext  # 导入购物上下文

from app.infra.agentcore.loop import AgentLoop, AgentResult  # 导入 Agent 循环与结果

from app.infra.agui.emitter import AGUIEmitter  # 导入 AGUI 发射器

from app.infra.agui.events import AGUIEvent, AGUIEventType, done, product_cards as product_cards_event, text_delta  # 导入 AGUI 事件

from app.infra.context import RequestContext, current_context  # 导入请求上下文与读取函数

from app.infra.llm.client import LLMClient  # 导入 LLM 客户端

from app.infra.observability.logger import TraceEvent, TraceLogger  # 导入追踪事件与日志器





# 持有全部业务 Tool，短任务直处理，复杂任务 task_dispatch fork 子 Agent

class MainAgent:

    """持有全部业务 Tool，短任务直处理，复杂任务 task_dispatch fork 子 Agent."""



    # 组装主 Agent 工具、子 Agent 引用与会话管理

    def __init__(

        self,

        llm: LLMClient,

        catalog_uc: CatalogSearchUseCase,

        prefs: PreferenceRepository,

        sessions_repo: SessionRepository,

        search_agent: SearchAgent,

        trade_agent: TradeAgent,

        sessions: SessionRegistry,

        trace: TraceLogger,

        prompts_path: Path,

    ) -> None:

        self.search_agent = search_agent  # 搜索子 Agent

        self.trade_agent = trade_agent  # 交易子 Agent

        self.sessions = sessions  # 会话注册表

        self.trace = trace  # 追踪器

        self.prefs = prefs  # 用户偏好仓储端口

        self.sessions_repo = sessions_repo  # 会话仓储端口

        prompts = yaml.safe_load(prompts_path.read_text(encoding="utf-8"))  # 加载 Prompt



        # 主 Agent 直接商品检索工具

        async def product_search(**kwargs):

            return await catalog_uc.execute(**kwargs)  # 委托检索用例执行



        # 记住用户偏好工具

        async def remember_preference(key: str, value: str, category: str | None = None):

            from app.infra.industry import get_active_industry  # 延迟导入

            ctx = current_context()  # 身份与租户取自请求上下文，不接受模型传入

            pref = await prefs.load_preference(ctx.tenant_id, ctx.user_id)  # 加载既有偏好

            cat = category or get_active_industry().preference_namespace  # 缺省使用行业偏好命名空间

            pref.set(cat, key, value)  # 写入偏好键值

            await prefs.save_preference(ctx.tenant_id, pref)  # 持久化偏好

            return {"saved": True, "key": key, "value": value, "category": cat}  # 返回保存结果



        # 读取用户偏好工具

        async def get_preferences():

            ctx = current_context()  # 读取当前请求上下文

            pref = await prefs.load_preference(ctx.tenant_id, ctx.user_id)  # 加载偏好

            return {"preferences": pref.preferences}  # 返回偏好字典



        self._dispatch_ctx: dict = {}  # task_dispatch 分派上下文



        # 分派子 Agent 工具（仅记录分派意图，后续由 handle 执行）

        async def task_dispatch(agent: str, task: str, parallel: bool = False):

            self._dispatch_ctx = {  # 记录本轮分派意图

                "dispatched": True,

                "agent": agent,

                "task": task,

                "parallel": parallel,

            }

            return {"dispatched": True, "agent": agent, "parallel": parallel}  # 回传给模型确认



        tools = {

            "product_search": (

                {"name": "product_search", "description": "主 Agent 直接检索商品", "parameters": {

                    "type": "object",

                    "properties": {

                        "query": {"type": "string"}, "max_price": {"type": "number"},

                        "avoid_materials": {"type": "array", "items": {"type": "string"}},

                        "tags": {"type": "array", "items": {"type": "string"}},

                    },

                    "required": ["query"],

                }},

                product_search,

            ),

            "remember_preference": (

                {"name": "remember_preference", "description": "长期偏好记忆", "parameters": {

                    "type": "object",

                    "properties": {"key": {"type": "string"}, "value": {"type": "string"}, "category": {"type": "string"}},

                    "required": ["key", "value"],

                }},

                remember_preference,

            ),

            "get_preferences": (

                {"name": "get_preferences", "description": "读取长期偏好", "parameters": {

                    "type": "object", "properties": {},

                }},

                get_preferences,

            ),

            "task_dispatch": (

                {"name": "task_dispatch", "description": "分派子 Agent：search 或 trade", "parameters": {

                    "type": "object",

                    "properties": {

                        "agent": {"type": "string", "enum": ["search", "trade"]},

                        "task": {"type": "string"},

                        "parallel": {"type": "boolean"},

                    },

                    "required": ["agent", "task"],

                }},

                task_dispatch,

            ),

        }

        self.loop = AgentLoop(llm, tools, trace, system_prompt=prompts["main_agent"], agent_name="main")  # 主 Agent 循环



    # 处理用户消息：意图路由、ReAct、子 Agent 分派、会话持久化

    async def handle(self, ctx: RequestContext, message: str) -> AgentResult:

        session = await self.sessions.get(ctx)  # 获取会话（内存未命中时从仓储恢复）

        session.add_message("user", message)  # 记录用户消息

        pref = await self.prefs.load_preference(ctx.tenant_id, ctx.user_id)  # 加载长期偏好

        profile = pref.to_profile_text()  # 转换为用户画像文本



        intent = self._parse_intent(message)  # 解析是否需要 fork 子 Agent

        if intent["fork"]:  # 复杂意图走 fork 路径

            result = await self._fork(ctx, message, intent, session, profile)

        else:

            result = await self._direct(ctx, message, session, profile)  # 简单意图直接处理



        await self.sessions_repo.save_session(ctx.tenant_id, ctx.session_id, ctx.user_id, session.messages, session.compressed_summary)  # 持久化会话

        result.metadata.setdefault("routing", "direct")  # 缺省标记为 direct 路由

        result.metadata["trace_id"] = ctx.trace_id  # 回传追踪 ID 便于前端与日志对账

        return result  # 返回执行结果





    # 流式处理入口：产出 AGUI 事件并在 done 中携带完整结果

    async def handle_stream(self, ctx: RequestContext, message: str, emitter: AGUIEmitter):

        session = await self.sessions.get(ctx)

        session.add_message("user", message)

        pref = await self.prefs.load_preference(ctx.tenant_id, ctx.user_id)

        profile = pref.to_profile_text()

        intent = self._parse_intent(message)

        if intent["fork"]:

            async for evt in self._fork_stream(ctx, message, intent, session, profile, emitter):

                yield evt

        else:

            async for evt in self._direct_stream(ctx, message, session, profile, emitter):

                yield evt

        await self.sessions_repo.save_session(ctx.tenant_id, ctx.session_id, ctx.user_id, session.messages, session.compressed_summary)





    # 直处理流式路径

    async def _direct_stream(self, ctx: RequestContext, message: str, session, profile: str, emitter: AGUIEmitter):

        self._dispatch_ctx = {}

        result_answer = ""

        tool_trace: list[dict] = []

        product_cards: list[dict] = []

        iterations = 0

        async for event in self.loop.run_stream(

            session_id=ctx.session_id,

            user_message=message,

            context=session.recent_messages(),

            extra_system=f"\n{profile}",

            emitter=emitter,

        ):

            if event.type == AGUIEventType.DONE:

                result_answer = event.data.get("answer", "")

                tool_trace = list(event.data.get("tool_trace", []))

                product_cards = list(event.data.get("product_cards", []))

                iterations = event.data.get("iterations", 0)

                if not self._dispatch_ctx.get("dispatched"):

                    event.data.setdefault("routing", "direct")

                    event.data["trace_id"] = ctx.trace_id

                    if product_cards:

                        card_evt = product_cards_event(ctx.session_id, product_cards)

                        await emitter.emit(card_evt)

                        yield card_evt

                    yield event

                continue

            yield event



        if self._dispatch_ctx.get("dispatched"):

            sub = await self._run_dispatched(ctx, message, profile)

            tool_trace.extend(sub.tool_trace)

            product_cards.extend(sub.product_cards)

            if sub.answer:

                result_answer = sub.answer

            for chunk in _chunk_text(result_answer):

                evt = text_delta(ctx.session_id, chunk)

                await emitter.emit(evt)

                yield evt

            if product_cards:

                card_evt = product_cards_event(ctx.session_id, product_cards)

                await emitter.emit(card_evt)

                yield card_evt

            metadata = {

                "answer": result_answer,

                "iterations": iterations,

                "tool_trace": tool_trace,

                "product_cards": product_cards,

                "routing": "task_dispatch",

                "trace_id": ctx.trace_id,

                "status": "completed",

            }

            done_evt = done(ctx.session_id, metadata)

            await emitter.emit(done_evt)

            yield done_evt



        session.add_message("assistant", result_answer)





    # Fork 路径流式：先执行 fork 逻辑，再 chunk 推送最终回答

    async def _fork_stream(self, ctx: RequestContext, message: str, intent: dict, session, profile: str, emitter: AGUIEmitter):

        result = await self._fork(ctx, message, intent, session, profile)

        if result.product_cards:

            card_evt = product_cards_event(ctx.session_id, result.product_cards)

            await emitter.emit(card_evt)

            yield card_evt

        for chunk in _chunk_text(result.answer):

            evt = text_delta(ctx.session_id, chunk)

            await emitter.emit(evt)

            yield evt

        metadata = dict(result.metadata)

        metadata.update(

            {

                "answer": result.answer,

                "iterations": result.iterations,

                "tool_trace": result.tool_trace,

                "product_cards": result.product_cards,

                "trace_id": ctx.trace_id,

                "status": result.status,

            }

        )

        done_evt = done(ctx.session_id, metadata)

        await emitter.emit(done_evt)

        yield done_evt



    # 直处理路径：主 Agent ReAct，必要时执行 LLM 请求的子 Agent 分派

    async def _direct(self, ctx: RequestContext, message: str, session, profile: str) -> AgentResult:

        self._dispatch_ctx = {}  # 清空上一轮分派上下文

        result = await self.loop.run(

            session_id=ctx.session_id,

            user_message=message,

            context=session.recent_messages(),  # 传入近期对话历史

            extra_system=f"\n{profile}",  # 注入用户画像

        )



        if self._dispatch_ctx.get("dispatched"):  # LLM 调用了 task_dispatch

            sub = await self._run_dispatched(ctx, message, profile)  # 执行子 Agent

            result.tool_trace.extend(sub.tool_trace)  # 合并工具轨迹

            result.product_cards.extend(sub.product_cards)  # 合并商品卡片

            if sub.answer:  # 子 Agent 产出回答时覆盖主回答

                result.answer = sub.answer

            result.metadata["routing"] = "task_dispatch"  # 标记路由方式



        session.add_message("assistant", result.answer)  # 记录助手回复

        return result  # 返回结果



    # Fork 路径：并行多平台搜索或单个子 Agent + 主 Agent 汇总

    async def _fork(self, ctx: RequestContext, message: str, intent: dict, session, profile: str) -> AgentResult:

        self.trace.log(TraceEvent(ctx.session_id, "main.fork", intent))  # 记录 fork 事件



        if intent["parallel"]:  # 多平台并行搜索

            from app.infra.industry import get_active_industry  # 延迟导入

            platforms = get_active_industry().platforms or ["amazon", "shopee", "temu"]  # 行业包平台列表

            results = await asyncio.gather(*[

                self.search_agent.run(ctx.derive(session_id=f"{ctx.session_id}:{p}"), f"[{p}] {message}", profile)  # 各平台并行检索

                for p in platforms

            ], return_exceptions=True)  # 单平台失败不拖垮整体

            ok = [r for r in results if isinstance(r, AgentResult)]  # 过滤出成功的子结果

            merged = "\n\n".join(r.answer or str(r.product_cards[:2]) for r in ok)  # 合并子结果文本

            synth = await self.loop.run(

                session_id=ctx.session_id,

                user_message=f"汇总多平台结果并回答：\n{merged}\n\n需求：{message}",

                context=session.recent_messages(),

                extra_system=f"\n{profile}",

            )  # 主 Agent 汇总

            for r in ok:  # 汇总各平台的轨迹与卡片

                synth.tool_trace.extend(r.tool_trace)

                synth.product_cards.extend(r.product_cards)

            synth.metadata["routing"] = "parallel_fork"  # 标记路由方式

            synth.metadata["fork_reason"] = intent["reason"]  # 记录 fork 原因

            synth.metadata["parallel_failed"] = len(results) - len(ok)  # 记录失败平台数

            session.add_message("assistant", synth.answer)  # 记录助手回复

            return synth



        if intent["agent"] == "trade":  # 交易类 fork

            shopping = ShoppingContext(  # 构造买家身份上下文

                user_id=ctx.user_id,

                session_id=ctx.session_id,

                shipping_country=ctx.shipping_country,

                preferences_summary=profile,

            )

            result = await self.trade_agent.run(ctx, message, shopping)

        else:  # 搜索类 fork

            result = await self.search_agent.run(ctx, message, profile)



        synth = await self.loop.run(

            session_id=ctx.session_id,

            user_message=f"子 Agent 结果：{result.answer}\n请回答：{message}",

            context=session.recent_messages(),

            extra_system=f"\n{profile}",

        )  # 主 Agent 综合子 Agent 结果

        synth.tool_trace.extend(result.tool_trace)  # 合并工具轨迹

        synth.product_cards.extend(result.product_cards)  # 合并商品卡片

        synth.metadata["routing"] = "sub_agent_fork"  # 标记路由方式

        synth.metadata["fork_reason"] = intent["reason"]  # 记录 fork 原因

        session.add_message("assistant", synth.answer)  # 记录助手回复

        return synth  # 返回汇总结果



    # 执行 task_dispatch 记录的子 Agent 任务

    async def _run_dispatched(self, ctx: RequestContext, message: str, profile: str) -> AgentResult:

        ctx_data = self._dispatch_ctx  # 读取分派上下文

        task = ctx_data.get("task", message)  # 取分派任务描述，缺省用原始消息

        if ctx_data.get("agent") == "trade":  # 分派给交易子 Agent

            shopping = ShoppingContext(

                user_id=ctx.user_id,

                session_id=ctx.session_id,

                shipping_country=ctx.shipping_country,

                preferences_summary=profile,

            )

            return await self.trade_agent.run(ctx, task, shopping)

        return await self.search_agent.run(ctx, task, profile)  # 默认分派给搜索子 Agent



    # 基于关键词启发式解析是否需要 fork 及 fork 类型

    @staticmethod

    def _parse_intent(message: str) -> dict:

        from app.infra.industry.intent_parser import active_intent_parser  # 延迟导入

        return active_intent_parser().parse_routing_dict(message)





# 将文本按配置 chunk 切分，供 fork 路径模拟流式输出

def _chunk_text(text: str, size: int | None = None) -> list[str]:

    step = max(1, size or settings.stream_chunk_size)

    if not text:

        return [""]

    return [text[i : i + step] for i in range(0, len(text), step)]
