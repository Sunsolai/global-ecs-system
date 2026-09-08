"""LLM 客户端（OpenAI 兼容 + mock）."""



import json  # 导入 JSON 模块

import re  # 导入正则表达式

import time  # 导入时间模块

from typing import Any, AsyncIterator  # 导入类型注解



from openai import AsyncOpenAI  # 导入 OpenAI 异步客户端



from app.config import settings  # 导入全局配置

from app.infra.context import current_context  # 导入当前请求上下文

from app.infra.governance.hub import GovernanceHub  # 导入工程治理门面

from app.infra.observability.cost import TokenUsage  # 导入 Token 用量

from app.infra.observability.metrics import MetricsCollector  # 导入指标收集器





# LLM 客户端：支持 live API 与 mock 规则响应

class LLMClient:

    # 根据配置初始化 live 或 mock 模式

    def __init__(self, governance: GovernanceHub | None = None, metrics: MetricsCollector | None = None) -> None:

        self.mode = settings.resolved_llm_mode()  # 解析实际运行模式

        self.governance = governance  # 工程治理门面，可选注入

        self.metrics = metrics  # 指标收集器，可选注入

        self._client: AsyncOpenAI | None = None  # OpenAI 客户端，mock 时为 None

        if self.mode == "live":  # live 模式

            self._client = AsyncOpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)  # 创建客户端



    # 发送 chat 请求，可选 tools 函数调用

    async def chat(

        self,

        messages: list[dict[str, str]],  # 对话消息列表

        *,

        tools: list[dict[str, Any]] | None = None,  # 可选工具 schema

        temperature: float = 0.2,  # 采样温度

    ) -> dict[str, Any]:

        if self.mode == "mock":  # mock 模式走规则引擎

            return self._record_mock_metrics(messages, self._mock_response(messages, tools))  # 记录 mock 指标

        async def _call_live() -> dict[str, Any]:  # live 模式实际 API 调用

            assert self._client  # live 模式必须有客户端

            kwargs: dict[str, Any] = {"model": settings.llm_model, "messages": messages, "temperature": temperature}  # 请求参数

            if tools:  # 有 tools 时启用 function calling

                kwargs["tools"] = tools

                kwargs["tool_choice"] = "auto"

            resp = await self._client.chat.completions.create(**kwargs)  # 调用 API

            msg = resp.choices[0].message  # 取首条回复

            tool_calls = None  # 默认无工具调用

            if msg.tool_calls:  # 存在工具调用时序列化

                tool_calls = [

                    {

                        "id": tc.id,

                        "type": "function",

                        "function": {"name": tc.function.name, "arguments": tc.function.arguments},

                    }

                    for tc in msg.tool_calls

                ]

            usage = {}  # 默认空 usage

            if resp.usage:  # API 返回 usage 时提取

                usage = {

                    "prompt_tokens": resp.usage.prompt_tokens or 0,

                    "completion_tokens": resp.usage.completion_tokens or 0,

                    "total_tokens": resp.usage.total_tokens or 0,

                }

            return {"content": msg.content or "", "tool_calls": tool_calls, "usage": usage}  # 返回内容、工具调用与用量



        started = time.monotonic()  # 记录开始时间

        status = "ok"  # 默认成功状态

        try:

            if self.governance:  # 注入治理门面时走统一保护

                result = await self.governance.execute_llm(_call_live)

            else:

                result = await _call_live()  # 无治理时直接调用

        except Exception:

            status = "error"  # 失败状态

            raise

        finally:

            self._observe_llm(started, status=status)  # 记录 LLM 耗时指标



        self._record_live_usage(result)  # 记录 live Token 与成本

        return {k: v for k, v in result.items() if k != "usage"}  # 剥离内部 usage 字段





    # 真流式 chat：mock 按 chunk 切分，live 走 OpenAI stream API

    async def chat_stream(

        self,

        messages: list[dict[str, str]],

        *,

        tools: list[dict[str, Any]] | None = None,

        temperature: float = 0.2,

    ) -> AsyncIterator[dict[str, Any]]:

        if self.mode == "mock":  # mock 模式模拟流式

            resp = self._record_mock_metrics(messages, self._mock_response(messages, tools))

            if resp.get("tool_calls"):  # 工具调用轮次不切片，一次性 complete

                yield {"type": "complete", "content": resp.get("content") or "", "tool_calls": resp["tool_calls"]}

                return

            content = resp.get("content") or ""

            step = max(1, settings.stream_chunk_size)  # 每 chunk 字符数

            for i in range(0, len(content), step):

                yield {"type": "content_delta", "delta": content[i : i + step]}

            yield {"type": "complete", "content": content, "tool_calls": None}

            return



        assert self._client  # live 模式必须有客户端

        kwargs: dict[str, Any] = {

            "model": settings.llm_model,

            "messages": messages,

            "temperature": temperature,

            "stream": True,

        }

        if tools:

            kwargs["tools"] = tools

            kwargs["tool_choice"] = "auto"



        started = time.monotonic()

        status = "ok"

        content_parts: list[str] = []

        tool_calls_acc: dict[int, dict[str, Any]] = {}

        has_tool_calls = False



        try:

            stream = await self._client.chat.completions.create(**kwargs)

            async for chunk in stream:

                if not chunk.choices:

                    continue

                delta = chunk.choices[0].delta

                if delta.content:

                    if not has_tool_calls:

                        content_parts.append(delta.content)

                        yield {"type": "content_delta", "delta": delta.content}

                if delta.tool_calls:

                    has_tool_calls = True

                    for tc in delta.tool_calls:

                        slot = tool_calls_acc.setdefault(

                            tc.index,

                            {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},

                        )

                        if tc.id:

                            slot["id"] = tc.id

                        if tc.function:

                            if tc.function.name:

                                slot["function"]["name"] = tc.function.name

                            if tc.function.arguments:

                                slot["function"]["arguments"] += tc.function.arguments

        except Exception:

            status = "error"

            raise

        finally:

            self._observe_llm(started, status=status)



        tool_calls = None

        if has_tool_calls:

            tool_calls = [tool_calls_acc[i] for i in sorted(tool_calls_acc)]

        yield {

            "type": "complete",

            "content": "".join(content_parts),

            "tool_calls": tool_calls,

        }



    # 记录 mock 模式 Token 估算与指标

    def _record_mock_metrics(self, messages: list[dict], result: dict[str, Any]) -> dict[str, Any]:

        started = time.monotonic()  # 记录开始时间

        completion = result.get("content") or ""  # 输出文本

        if result.get("tool_calls"):  # 工具调用场景补估算输出

            completion = json.dumps(result["tool_calls"], ensure_ascii=False)

        self._observe_llm(started, status="mock")  # 记录 mock 耗时

        if self.metrics:  # 有指标收集器时估算 Token

            usage = self.metrics.cost.estimate_from_messages(

                messages,

                model=settings.llm_model,

                completion_text=completion,

            )

            self.metrics.cost.record(usage, tenant_id=current_context().tenant_id)  # 按租户累计

            self.metrics.inc("llm.tokens.total", usage.total_tokens)  # Token 计数

            self.metrics.inc("llm.cost.usd", usage.cost_usd)  # 成本计数

        return result  # 返回 mock 响应



    # 记录 live 模式 Token 与成本

    def _record_live_usage(self, result: dict[str, Any]) -> None:

        if not self.metrics:  # 无指标收集器

            return

        usage_raw = result.get("usage") or {}  # API 返回的 usage 字段

        prompt_tokens = int(usage_raw.get("prompt_tokens") or 0)  # 输入 Token

        completion_tokens = int(usage_raw.get("completion_tokens") or 0)  # 输出 Token

        if prompt_tokens == 0 and completion_tokens == 0:  # 缺失 usage 时跳过

            return

        from app.infra.observability.cost import calculate_cost  # 延迟导入避免循环



        usage = TokenUsage(

            model=settings.llm_model,

            prompt_tokens=prompt_tokens,

            completion_tokens=completion_tokens,

            total_tokens=prompt_tokens + completion_tokens,

            cost_usd=calculate_cost(settings.llm_model, prompt_tokens, completion_tokens),

        )

        self.metrics.cost.record(usage, tenant_id=current_context().tenant_id)  # 按租户累计

        self.metrics.inc("llm.tokens.total", usage.total_tokens)  # Token 计数

        self.metrics.inc("llm.cost.usd", usage.cost_usd)  # 成本计数



    # 记录 LLM 调用耗时指标

    def _observe_llm(self, started: float, *, status: str) -> None:

        if not self.metrics:  # 无指标收集器

            return

        elapsed = time.monotonic() - started  # 耗时秒数

        self.metrics.inc("llm.requests.total", labels={"mode": self.mode, "status": status})  # 请求计数

        self.metrics.observe("llm.latency", elapsed, labels={"mode": self.mode})  # 延迟直方图



    # Mock 响应：根据用户文本与可用工具名规则匹配

    def _mock_response(self, messages: list[dict], tools: list[dict] | None) -> dict[str, Any]:

        if any(msg.get("role") == "tool" for msg in messages):  # 已有 tool 结果，生成最终回答

            return {"content": self._final_answer(messages), "tool_calls": None}



        user_text = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")  # 最近用户消息

        if not tools:  # 无工具直接回答

            return {"content": self._final_answer(messages), "tool_calls": None}



        tool_names = {t["function"]["name"] for t in tools}  # 可用工具名集合

        rules = LLMClient._industry_mock_rules()  # 行业 Mock 规则

        recall = rules.get("preference_recall", {})

        recall_kw = recall.get("trigger_keywords", ["偏好", "之前"])

        remember = rules.get("remember_preference", {})

        remember_trigger = remember.get("trigger", "记住")

        dispatch_kw = LLMClient._industry_intent_rules().get("task_dispatch_keywords", ["亚马逊", "amazon", "多平台"])

        search_cfg = rules.get("search_defaults", {})



        if "get_preferences" in tool_names and any(k in user_text for k in recall_kw):  # 读偏好

            return self._tool("get_preferences", {})

        if "remember_preference" in tool_names and remember_trigger in user_text:  # 记偏好

            return self._tool("remember_preference", remember.get("args", {"key": "avoid_materials", "value": "塑料", "category": "travel"}))

        if "task_dispatch" in tool_names and any(k in user_text.lower() for k in [x.lower() for x in dispatch_kw]):  # 多平台分派

            return self._tool("task_dispatch", {"agent": "search", "task": user_text, "parallel": True})

        if "create_order" in tool_names and ("下单" in user_text or "购买" in user_text):  # 下单

            return self._tool("create_order", {"product_id": "p001"})

        if "query_orders" in tool_names and "订单" in user_text:  # 查订单

            return self._tool("query_orders", {})

        if "product_search" in tool_names or "search_products" in tool_names:  # 商品检索

            from app.infra.industry.intent_parser import active_intent_parser  # 延迟导入

            name = "product_search" if "product_search" in tool_names else "search_products"

            args = active_intent_parser().build_search_args(user_text, LLMClient._industry_mock_rules())

            return self._tool(name, args)

        return {"content": self._final_answer(messages), "tool_calls": None}  # 无规则匹配时直接回答



    # 构造 mock 工具调用响应

    @staticmethod

    def _tool(name: str, args: dict) -> dict:

        return {

            "content": "",

            "tool_calls": [{"id": f"mock_{name}", "type": "function", "function": {"name": name, "arguments": json.dumps(args, ensure_ascii=False)}}],

        }



    # 根据用户消息与 tool 结果生成 mock 最终回答

    @staticmethod

    def _final_answer(messages: list[dict]) -> str:

        user_text = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")  # 用户消息

        tool_payload = next((m["content"] for m in reversed(messages) if m.get("role") == "tool"), "")  # 最近 tool 结果

        rules = LLMClient._industry_mock_rules()

        search_cfg = rules.get("search_defaults", {})

        backpack_kw = search_cfg.get("backpack_keyword", "背包")



        if "下单" in user_text or "购买" in user_text:  # 下单场景

            return "订单已创建，状态：created。你可以在订单列表中查看详情。"

        if "订单" in user_text and "查询" in user_text:  # 查单场景

            return "你当前有 0 笔进行中订单。"

        if backpack_kw and backpack_kw in user_text:  # 关键词推荐

            return rules.get("backpack_answer", "推荐：碳纤维旅行背包 40L（299元），轻量耐用，符合预算。")

        recall = rules.get("preference_recall", {})

        recall_kw = recall.get("trigger_keywords", ["偏好", "之前"])

        if any(k in user_text for k in recall_kw):  # 偏好读取

            return recall.get("answer", "已读取长期偏好。")

        remember = rules.get("remember_preference", {})

        if remember.get("trigger", "记住") in user_text:  # 偏好记忆

            return rules.get("remember_confirm", {}).get("answer", "已记录偏好。")



        try:

            data = json.loads(tool_payload) if tool_payload else {}  # 解析 tool JSON

            products = data.get("products", [])  # 提取商品列表

            if products:  # 有商品时格式化列表

                lines = ["已检索到以下商品："]

                for p in products[:3]:

                    lines.append(f"- {p['title']}（{p['price']}元，评分 {p['rating']}）")

                return "\n".join(lines)

        except json.JSONDecodeError:

            pass  # 解析失败走默认回答

        return "已根据需求完成检索，推荐铝合金登山杖、牛津布收纳袋、钛合金餐具套装。"  # 默认兜底回答



    # 读取行业 Mock 规则，未加载时返回空 dict

    @staticmethod

    def _industry_mock_rules() -> dict[str, Any]:

        try:

            from app.infra.industry import get_active_industry

            return get_active_industry().mock_rules

        except RuntimeError:

            return {}



    # 读取行业意图规则，未加载时返回空 dict

    @staticmethod

    def _industry_intent_rules() -> dict[str, Any]:

        try:

            from app.infra.industry import get_active_industry

            return get_active_industry().intent_rules

        except RuntimeError:

            return {}


