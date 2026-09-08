# Globex 跨境电商 Agent — AI Agent 应用开发面试 QA 汇总

> 基于 **Globex v3.0** 多限界上下文架构整理，覆盖 DDD 洋葱、三 Agent 编排、RAG、治理、Harness 评测与四大业务闭环等考点。  
> v1.0 `globex/` Skill 架构已移除，本文以 `app/contexts/` + `app/infra/` 为准。  
> 项目定位：跨境电商 AI Agent 平台，采用 DDD 洋葱架构 + 多限界上下文 + 共享 AI Infra 底座。

---

## 目录

1. [项目概览与业务场景](#1-项目概览与业务场景)
2. [系统架构与设计模式](#2-系统架构与设计模式)
3. [Agent 核心机制](#3-agent-核心机制)
4. [多 Agent 编排与路由](#4-多-agent-编排与路由)
5. [工具调用（Tool Calling）](#5-工具调用tool-calling)
6. [RAG 与混合检索](#6-rag-与混合检索)
7. [记忆系统](#7-记忆系统)
8. [上下文管理与 Prompt Cache](#8-上下文管理与-prompt-cache)
9. [前后端协议与 AGUI](#9-前后端协议与-agui)
10. [评测体系（Eval Harness）](#10-评测体系eval-harness)
11. [工程治理与生产部署](#11-工程治理与生产部署)
12. [常见追问与开放题](#12-常见追问与开放题)
13. [面试速记卡片](#13-面试速记卡片)

---

## 1. 项目概览与业务场景

### Q1：请用 2 分钟介绍这个项目。

**参考答案：**

Globex 是一个**跨境电商智能导购 Agent 系统**，面向「找商品 → 记偏好 → 下单/查单」的完整购物流程。核心能力包括：

- **自然语言商品检索**：用户说「300 元以内、抗造耐摔、不要塑料的旅行装备」，Agent 自动解析预算/材质/标签约束并召回商品。
- **长期偏好记忆**：跨会话记住用户「不喜欢塑料」「预算 500 以内」等偏好。
- **订单交易**：创建、查询、取消订单，注入买家身份与收货国家上下文。
- **多平台并行搜索**：检测到 Amazon/Shopee/Temu 等多平台意图时，fork 子 Agent 并行检索后汇总。

技术栈：Python FastAPI 后端 + React/Vite 前端 + SQLite/Redis + OpenAI 兼容 LLM API；无 API Key 时自动降级 mock 模式，可本地演示。

---

### Q2：为什么选择 Agent 架构而不是传统搜索 + 规则引擎？

**参考答案：**

| 维度 | 传统方案 | Agent 方案（本项目） |
|------|----------|----------------------|
| 意图理解 | 固定槽位/正则 | LLM 自然语言理解 + 工具参数抽取 |
| 多步任务 | 硬编码流程 | ReAct 循环：推理 → 调工具 → 再推理 |
| 扩展性 | 每加功能改代码 | 注册新 Tool + Prompt 即可 |
| 容错 | 规则漏匹配即失败 | 工具超时/失败可告知用户，评测约束防幻觉 |

本项目在 `MainAgent` 中同时保留**启发式 fork**（关键词检测多平台/交易/深度分析）和 **LLM 驱动的 task_dispatch**，兼顾可控性与灵活性。

---

### Q3：项目的核心差异化技术点有哪些？（简历/面试亮点）

**参考答案：**

1. **三塔编码（Triple Tower）**：Query / User / Item 独立向量空间，语义通道与个性化通道解耦。
2. **混合检索（Hybrid Search）**：Semantic + FullText + Tags 加权，OpenSearch 风格。
3. **Cache Breakpoint 上下文压缩**：平衡 Prompt Cache 命中率与上下文窗口限制。
4. **Supervisor-Worker 多 Agent**：MainAgent 调度 SearchAgent / TradeAgent，支持并行 fork。
5. **AGUI 事件协议**：WebSocket 推送 reply_stream / product_card / agent_status。
6. **YAML Eval Harness**：回归用例 + 工具调用断言 + 防幻觉检查。

---

## 2. 系统架构与设计模式

### Q4：项目采用什么架构？各层职责是什么？

**参考答案：**

采用 **DDD 洋葱架构（Onion Architecture）**，依赖方向由外向内：

```
app/
├── domain/           # 领域层：Product、Order、Preference、Session、Tariff 等领域模型
├── application/      # 应用层：UseCase + 三 Agent + Prompts
├── infrastructure/   # 基础设施：LLM、混合检索、SQLite、Redis、Tracing
├── presentation/     # 表现层：FastAPI REST + WebSocket + AGUI 事件
├── composition.py    # 依赖注入容器（DI Container）
└── worker.py         # 异步 Worker 入口
frontend/             # React + Vite + TypeScript 聊天 UI
```

**关键原则：**
- **Domain 不依赖外层**：`Product`、`ShoppingContext` 等领域对象不含 IO 逻辑。
- **Application 编排业务**：`CatalogSearchUseCase`、`MainAgent` 协调领域与基础设施。
- **Infrastructure 可替换**：LLM 有 live/mock 双模式；缓存 Redis 不可用时降级内存。
- **Composition Root 统一装配**：`create_container()` 是唯一的对象图构建入口。

---

### Q5：为什么用依赖注入容器？不用会怎样？

**参考答案：**

`composition.py` 中的 `Container` dataclass 集中创建并持有：

```python
llm → repo → cache → engine → catalog_uc → orders
     → search_agent / trade_agent → main_agent → orchestrator
```

**好处：**
1. **API 与 Worker 共享同一套依赖**（`routes.py` 和 `worker.py` 都调用 `create_container()`）。
2. **测试可注入 Mock**：EvalRunner 直接传入 Container，无需启动 HTTP 服务。
3. **避免全局单例混乱**：除 FastAPI lifespan 中的 `container` 外，不在模块级散落实例化。

**不用 DI 的问题：** Agent、UseCase、Repository 互相 `new`，改一个构造函数要改多处；难以做集成测试和 mock 切换。

---

### Q6：Orchestrator 和 MainAgent 的关系？是否多余？

**参考答案：**

当前 `Orchestrator` 是薄封装，仅将请求委托给 `MainAgent.handle()`：

```python
class Orchestrator:
    async def run(self, session_id, user_id, message) -> AgentResult:
        return await self.main_agent.handle(session_id, user_id, message)
```

**设计意图：**
- 为后续扩展预留入口：Human-in-the-loop 审批、A/B 路由、多 MainAgent 策略切换。
- Presentation 层只依赖 `Orchestrator`，不直接耦合 `MainAgent` 实现细节。

**面试加分点：** 承认当前是 YAGNI（You Aren't Gonna Need It）占位，但说明扩展场景（如接入 LangGraph 状态机、外部工作流引擎）时 Orchestrator 会成为真正的编排层。

---

## 3. Agent 核心机制

### Q7：什么是 ReAct？本项目如何实现？

**参考答案：**

**ReAct = Reasoning + Acting**：LLM 交替进行「推理」和「行动（调工具）」，直到产出最终回答。

本项目 `AgentLoop`（`app/application/agents/agent_loop.py`）实现标准 ReAct 循环：

```
for iteration in 1..max_iterations:
    1. ContextCompressor.compress(messages)   # 必要时压缩上下文
    2. resp = llm.chat(messages, tools=schemas)
    3. if 无 tool_calls → 返回最终 answer
    4. 执行每个 tool_call（带 asyncio.wait_for 超时）
    5. 将 tool 结果 append 到 messages
    6. 继续下一轮
→ 达到 max_iterations 返回兜底文案
```

**关键数据结构 `AgentResult`：**
- `answer`：最终文本
- `tool_trace`：工具调用轨迹（评测断言用）
- `product_cards`：检索到的商品卡片
- `iterations`：实际迭代次数
- `metadata`：路由方式、耗时等

---

### Q8：max_iterations 设多少？主 Agent 和子 Agent 为何不同？

**参考答案：**

| 配置项 | 默认值 | 说明 |
|--------|--------|------|
| `max_iterations` | 12 | 主 Agent，可能多轮检索+偏好+分派 |
| `sub_agent_max_iterations` | 6 | SearchAgent / TradeAgent，任务更聚焦 |

**权衡：**
- 太低：复杂多步任务提前截断，用户体验差。
- 太高：Token 成本上升、延迟增加、可能陷入工具调用循环。

子 Agent 职责单一（只搜或只交易），6 轮通常足够；主 Agent 需要协调多个工具链，给 12 轮余量。

---

### Q9：LLM 的 mock 模式如何工作？为什么需要它？

**参考答案：**

`LLMClient` 根据 `settings.resolved_llm_mode()` 决定 live/mock：

```python
return "live" if self.llm_api_key else "mock"  # auto 模式
```

**Mock 规则引擎**（`_mock_response`）基于关键词匹配工具：
- 「偏好/之前」→ `get_preferences`
- 「记住」→ `remember_preference`
- 「下单/购买」→ `create_order`
- 「不要塑料」→ `product_search` + `avoid_materials: ["塑料"]`
- 已有 tool 结果 → 生成 `_final_answer`

**价值：**
1. CI/CD 和无 Key 环境可跑通全链路。
2. Eval Harness 结果确定性，便于回归。
3. 前端开发不依赖外部 API。

**局限：** Mock 无法覆盖复杂语义，生产必须用 live 模式 + 真实 Prompt。

---

### Q10：Tool 超时如何处理？工具报错 Agent 会怎样？

**参考答案：**

```python
result = await asyncio.wait_for(handler(**args), timeout=settings.tool_timeout)  # 默认 15s
```

| 异常 | 处理 | 写入 messages |
|------|------|---------------|
| `TimeoutError` | status=timeout | `{"error": "timeout"}` |
| 其他 Exception | status=error | `{"error": str(exc)}` |
| 未知工具 | status=ok（但 error 字段） | `{"error": "unknown tool"}` |

LLM 收到 tool 错误 JSON 后，Prompt 要求「工具失败如实告知，不编造」。Eval 用例 `tool_error_no_hallucination` 断言回答中不含「编造」。

**工程最佳实践：**
- 错误信息结构化，便于 LLM 理解。
- Trace 记录 `tool_trace` 供排查。
- 评测约束防止幻觉商品/订单。

---

## 4. 多 Agent 编排与路由

### Q11：三 Agent 体系如何分工？

**参考答案：**

| Agent | 代号 | 职责 | 工具 |
|-------|------|------|------|
| **MainAgent** | CommerceConcierge | 超级调度器，短任务直处理 | product_search, remember/get_preferences, task_dispatch |
| **SearchAgent** | CatalogSearchAgent | 商品检索专家 | product_search, search_products（别名） |
| **TradeAgent** | OrderTradeAgent | 订单交易专家 | create_order, query_orders, cancel_order |

**Prompt 定义**（`globex.yml`）明确各 Agent 角色边界，避免职责越界。

---

### Q12：什么情况下 fork 子 Agent？有几种 fork 模式？

**参考答案：**

**触发条件**（`MainAgent._parse_intent` 启发式 + LLM `task_dispatch`）：

1. **parallel**：消息含 ≥2 个多平台关键词（amazon/shopee/temu/多平台）
2. **trade**：含「下单/购买/订单/取消订单」
3. **deep_chain**：含「对比/详细分析/全面调研」且消息 >30 字

**Fork 模式：**

| 模式 | 实现 | metadata.routing |
|------|------|------------------|
| 直接处理 | MainAgent.loop.run | direct |
| LLM task_dispatch | `_run_dispatched` → 子 Agent | task_dispatch |
| 启发式单 fork | 子 Agent → MainAgent 汇总 | sub_agent_fork |
| 并行多平台 | asyncio.gather 3 平台 SearchAgent → 汇总 | parallel_fork |

**globex 包中的 router** 还定义了 `CONTEXT_ISOLATION`（tool_call_depth ≥ 3）和 `DEEP_CHAIN` 等更细粒度策略。

---

### Q13：并行 fork 后如何汇总结果？有什么坑？

**参考答案：**

```python
results = await asyncio.gather(*[
    self.search_agent.run(f"{session_id}:{p}", f"[{p}] {message}", profile)
    for p in ["amazon", "shopee", "temu"]
])
merged = "\n\n".join(r.answer or str(r.product_cards[:2]) for r in results)
synth = await self.loop.run(session_id, f"汇总多平台结果并回答：\n{merged}\n\n需求：{message}", ...)
```

**汇总策略：** 主 Agent 二次 LLM 调用，将多平台子结果 + 原始需求合成最终回答。

**潜在问题与对策：**

| 问题 | 对策 |
|------|------|
| 子 Agent 结果过长 | 只取 answer 或 product_cards[:2] |
| 部分子 Agent 失败 | gather 默认不捕获异常，可加 `return_exceptions=True` |
| Token 爆炸 | 汇总前截断 + ContextCompressor |
| 重复商品 | 汇总 Prompt 要求去重对比 |

---

### Q14：Supervisor-Worker vs 单 Agent 多 Tool，如何选择？

**参考答案：**

**本项目选择 Supervisor-Worker 的原因：**

1. **Prompt 隔离**：SearchAgent 专注 Query Rewriting + 召回，TradeAgent 专注订单状态机，减少主 Prompt 长度。
2. **并行能力**：多平台搜索可 `asyncio.gather` 真正并行。
3. **迭代预算分离**：子 Agent max_iterations=6，避免主 Agent 被检索细节消耗轮次。
4. **上下文隔离**：fork 时使用独立 session_id（如 `{session_id}:amazon`），避免 tool 消息污染主对话。

**单 Agent 多 Tool 适用场景：** 工具少、流程短、无并行需求。本项目工具链较长（检索→偏好→分派→交易），多 Agent 更合适。

---

## 5. 工具调用（Tool Calling）

### Q15：Tool 是如何注册和暴露给 LLM 的？

**参考答案：**

工具注册为 `dict[str, tuple[dict, ToolHandler]]`：

```python
tools = {
    "product_search": (
        {"name": "product_search", "description": "...", "parameters": {...}},  # JSON Schema
        product_search,  # async handler
    ),
}
```

`AgentLoop._tool_schemas()` 转为 OpenAI Function Calling 格式：

```python
[{"type": "function", "function": schema} for schema, _ in self.tools.values()]
```

LLM 返回 `tool_calls` 后，按 name 查找 handler，解析 JSON arguments，执行并 append tool message。

---

### Q16：task_dispatch 为何只记录意图而不立即执行子 Agent？

**参考答案：**

`task_dispatch` 工具 handler 仅写入 `self._dispatch_ctx`：

```python
async def task_dispatch(agent, task, parallel=False, ...):
    self._dispatch_ctx = {"dispatched": True, "agent": agent, ...}
    return {"dispatched": True, "agent": agent, "parallel": parallel}
```

**原因：**
1. ReAct 循环内 LLM 可能还会继续调其他工具（如先 remember_preference 再 dispatch）。
2. 等 loop.run 结束后，`handle()` 检查 `_dispatch_ctx`，统一调用 `_run_dispatched`。
3. 避免在 tool handler 内嵌套完整子 Agent 循环，防止递归和 trace 混乱。

**面试点：** 这是「工具即信号 vs 工具即执行」的设计选择；本项目采用「信号 + 外层编排」。

---

### Q17：ShoppingContext 如何注入 TradeAgent？

**参考答案：**

`ShoppingContext` 是领域对象，包含 `user_id`、`session_id`、`buyer_name`、`shipping_country`、`preferences_summary`。

TradeAgent.run() 时：

```python
self._ctx = ctx  # 注入实例变量
extra = f"\n买家：{ctx.buyer_name}，目的地：{ctx.shipping_country}\n{ctx.preferences_summary}"
await self.loop.run(..., extra_system=extra)
```

工具 handler 内通过 `self._ctx.user_id` 获取买家 ID，避免 LLM 编造 user_id。

**注意：** 实例变量注入非线程安全；当前 asyncio 单线程模型下可接受，多 Worker 需 per-request 上下文。

---

## 6. RAG 与混合检索

### Q18：什么是三塔编码？本项目如何实现？

**参考答案：**

**三塔（Triple Tower）** 指 Query、User、Item 三个独立编码塔：

| 塔 | 输入 | 用途 |
|----|------|------|
| Query Tower | 用户查询 | 语义匹配 |
| User Tower | 用户画像文本 | 个性化召回 |
| Item Tower | 商品 title+description+tags | 商品向量 |

`TripleTowerEncoder` 实现：
- Mock：MD5 哈希确定性向量（无 API Key 可用）
- Live：`embed_live()` 调用 OpenAI Embedding API

**融合公式**（有个性化时）：
```python
semantic = 0.7 * cosine(q_vec, i_vec) + 0.3 * cosine(u_vec, i_vec)
```

语义通道与个性化通道解耦，便于独立优化和 A/B 测试。

---

### Q19：混合检索的打分公式是什么？

**参考答案：**

```python
final = (
    0.45 * semantic      # 语义向量相似度
  + 0.30 * fulltext      # 全文字符命中
  + 0.25 * tag_score     # 标签匹配比例
  + 0.05 * product.rating  # 评分加权
)
```

**过滤条件**（硬过滤，不参与打分）：
- `max_price`、`category`、`platform`
- `avoid_materials`（材质黑名单）

**排序**：分数降序 → 评分降序 → 价格升序。

**降级路径**：Embedding 异常 → `keyword_fallback()` 子串匹配。

---

### Q20：Query Rewriting 在哪里做？

**参考答案：**

SearchAgent 的 Prompt 定义流程为「Query Rewriting → Embedding + Rerank → Top-k」，实际 Query Rewriting 由 **SearchAgent 的 LLM ReAct 循环**完成：LLM 理解用户自然语言后，构造 `product_search` 的参数（query、max_price、avoid_materials、tags、platform）。

**即：** 不是单独的 Rewriting 模块，而是 Agent 的推理能力 + Tool 参数抽取。

**可扩展：** 增加独立 `rewrite_query` 工具或在 CatalogSearchUseCase 前加 LLM 预处理步骤。

---

### Q21：检索结果如何缓存？Cache Key 如何设计？

**参考答案：**

`CatalogSearchUseCase.execute()`：

```python
cache_key = f"search:{query}:{max_price}:{avoid_materials}:{tags}:{platform}"
cached = await self.cache.get(cache_key)
```

- **Backend**：Redis 优先，无 Redis 降级内存（`CacheBackend`）。
- **TTL**：默认 300 秒（`cache_ttl`）。
- **返回字段**：`cached: true/false`、`recall_path: cache | hybrid | fallback`

**Cache Key 注意：** 未包含 `user_profile`，个性化结果可能被错误复用——生产环境应将 profile hash 纳入 key 或缩短 TTL。

---

## 7. 记忆系统

### Q22：项目有几层记忆？各自存什么？

**参考答案：**

| 层级 | 实现 | 存储 | 内容 |
|------|------|------|------|
| **短期/会话记忆** | `SessionRegistry` + `SessionState` | 内存 + SQLite 持久化 | 最近 20 条 messages、compressed_summary |
| **长期记忆** | `remember_preference` / `get_preferences` | SQLite `preferences` 表 | 用户偏好（category/key/value） |
| **globex 包记忆** | `MemoryStore` | JSON 文件 | SessionMemory + LongTermMemory |

**注入方式：** 长期偏好转为 `pref.to_profile_text()`，append 到 MainAgent 的 `extra_system`。

---

### Q23：如何实现「根据我之前的偏好推荐」？

**参考答案：**

1. 用户历史通过 `remember_preference` 写入 SQLite。
2. 新会话 MainAgent.handle() 加载 `repo.load_preference(user_id)`。
3. Prompt + 用户消息触发 LLM 调用 `get_preferences` 或直接注入 profile。
4. Mock 模式：含「偏好/之前」关键词 → 自动调 `get_preferences`。

Eval 用例 `long_term_memory_recall` 断言必须调用 `get_preferences`。

---

### Q24：多轮对话如何保持事实一致？

**参考答案：**

1. **SessionState.messages** 持久化到 SQLite，重启可恢复。
2. **recent_messages(limit=20)** 传入 AgentLoop context。
3. **ContextCompressor** 超阈值时将旧消息摘要为 `[历史摘要]` system 消息。
4. **compressed_summary** 字段跨轮累积摘要。

Eval 用例 `multi_turn_fact_retention` 验证预算是 300、要背包时检索结果含「背包」。

---

## 8. 上下文管理与 Prompt Cache

### Q25：什么是 Cache Breakpoint？本项目如何实现？

**参考答案：**

**Cache Breakpoint** 是 Anthropic 等提出的 Prompt Cache 优化概念：将**稳定的前缀**（system prompt、工具 schema）与**变化的后缀**（对话历史）分离，使前缀可被 LLM 提供商缓存，降低成本和延迟。

本项目的 `ContextCompressor` 实现类似思路：

```python
if total_tokens <= breakpoint:  # 默认 4000
    return messages, summary  # 不压缩

# 超出阈值：
# - 保留全部 system 消息
# - 旧消息摘要合并到 [历史摘要]
# - 只保留最近 4 条非 system 消息
```

**权衡：**
- 压缩太少 → 超窗口、Cache 失效
- 压缩太多 → 丢失细节、多轮事实漂移

---

### Q26：token 估算为什么用 len(content)//2？

**参考答案：**

```python
total = sum(len(m.get("content", "")) // 2 for m in messages)
```

这是**粗略启发式**：中文约 1 字 ≈ 1–2 token，英文约 4 字符 ≈ 1 token，`//2` 是工程上的折中。

**生产改进：** 使用 `tiktoken` 或模型官方 tokenizer 精确计数；按模型分别配置 breakpoint。

---

## 9. 前后端协议与 AGUI

### Q27：AGUI 协议是什么？有哪些事件类型？

**参考答案：**

**AGUI（Agent GUI）** 是本项目定义的 Agent ↔ 前端 WebSocket 事件协议：

| 事件类型 | 子事件 | 用途 |
|----------|--------|------|
| `reply_stream` | text_delta | 流式文本（当前为整段推送） |
| `product_card` | render | 商品卡片列表 |
| `agent_status` | update | Agent 状态（thinking 等） |
| `tool_call` | — | 工具调用（预留） |
| `error` | — | 错误 |
| `done` | complete | 对话结束 + metadata |

**事件结构：**
```json
{
  "type": "product_card",
  "event": "render",
  "session_id": "...",
  "event_id": "...",
  "timestamp": 1234567890.0,
  "data": {"cards": [...]}
}
```

---

### Q28：HTTP 和 WebSocket 如何配合？

**参考答案：**

1. 前端 `useChat` Hook 先建立 WebSocket `/ws/{session_id}`。
2. 用户发消息 → POST `/chat`（同步等待 Agent 完成）。
3. 后端处理过程中通过 `ws_manager.emit()` 推送 AGUI 事件。
4. HTTP 响应返回完整 `ChatResponse`（answer、product_cards、tool_trace）。

**当前局限：** 回复是完成后整段 `text_delta` 推送，非真正 token 级流式。扩展方向：AgentLoop 内逐 chunk 推送。

---

### Q29：前端 Agent 时间线如何实现？

**参考答案：**

`useChat.ts` 监听 WebSocket 消息，解析 `AGUIEvent`，调用 `formatTimelineLabel()` 转为 Timeline 展示：

- `agent_status` → 「main · thinking」
- `product_card` → 「商品卡片 · N 件商品」
- `done` → 「完成」

`AgentTimeline.tsx` 组件渲染侧边栏，让用户感知 Agent 执行过程（可观测性的一部分）。

---

## 10. 评测体系（Eval Harness）

### Q30：如何对 Agent 做自动化评测？

**参考答案：**

**EvalRunner**（`app/eval/runner.py`）加载 `eval/cases.yaml`，逐条执行：

```yaml
cases:
  - id: budget_material_filter
    query: "帮我找一套300元以内、抗造耐摔、不要塑料的旅行装备"
    expectations:
      must_call_tool: product_search
      must_not_contain: ["塑料折叠水杯", "塑料旅行分装瓶"]
```

**断言类型：**

| 断言 | 说明 |
|------|------|
| `must_call_tool` | tool_trace 中必须出现 |
| `must_contain` | answer 含关键词 |
| `must_not_contain` | answer 不含违禁词 |
| `no_hallucination_on_tool_error` | 工具失败时不编造 |

**运行方式：**
```bash
python main.py eval
curl -X POST http://localhost:8000/eval/run
```

---

### Q31：Eval 与单元测试的区别？如何补充 LLM-as-Judge？

**参考答案：**

| 类型 | Eval Harness | 单元测试 |
|------|--------------|----------|
| 对象 | 端到端 Agent 行为 | 单个函数/类 |
| 断言 | 工具调用 + 输出关键词 | 精确 equality |
| 成本 | 需调 LLM（或 mock） | 毫秒级 |
| 稳定性 | Mock 模式确定性；Live 有波动 | 完全确定 |

**LLM-as-Judge 扩展**（代码注释已预留）：
- 用另一个 LLM 对 answer 做 1–5 分 relevance/accuracy 评分。
- 适合开放域回答质量，但不适合硬约束（必须用规则断言）。

**最佳实践：** 规则断言（must_call_tool）+ 抽样 LLM Judge + 人工 Golden Set。

---

## 11. 工程治理与生产部署

### Q32：项目有哪些工程治理机制？

**参考答案：**

| 机制 | 实现 | 配置 |
|------|------|------|
| **限流** | `rate_limiter.py` | `rate_limit_rpm=60` |
| **重试** | `retry.py` | `retry_max_attempts=3` |
| **熔断** | `CircuitBreaker` | 连续失败 5 次 → OPEN 30s |
| **工具超时** | `asyncio.wait_for` | `tool_timeout=15s` |
| **Tracing** | `TraceLogger` → JSONL | 按 session 记录 iteration/tool 事件 |
| **Metrics** | `MetricsCollector` | `/metrics` 端点 |

**熔断器状态机：** CLOSED →（失败达阈值）→ OPEN →（超时）→ HALF_OPEN →（成功）→ CLOSED

---

### Q33：Docker 部署架构是怎样的？

**参考答案：**

`docker/docker-compose.yaml`：

| 服务 | 端口 | 职责 |
|------|------|------|
| frontend | 80 | Nginx 静态资源 + `/api`、`/ws` 反代 |
| app | 8000 | FastAPI 后端 |
| redis | 6379 | 缓存 |
| worker | — | 后台 Worker（当前为心跳占位） |

**生产 overlay**（`docker-compose.prod.yaml`）：
- 仅 frontend 对外（8080）
- 资源限制、日志轮转
- 命名卷持久化 SQLite + Redis
- healthcheck + restart 策略

---

### Q34：如何做 Agent 系统的可观测性？

**参考答案：**

本项目三层可观测：

1. **Trace 事件**：`TraceEvent(session_id, event_type, payload)` 写 JSONL，如 `main.iteration`、`main.fork`、`search.iteration`。
2. **Tool Trace**：`AgentResult.tool_trace` 返回给前端/HTTP，记录 tool/args/status。
3. **AGUI 事件**：实时推送 agent_status 到前端时间线。

**生产扩展：**
- OpenTelemetry 导出 trace
- 结构化日志 + session_id 关联
- 成本监控（token 用量 per request）
- 告警：max_iterations 触发率、工具 timeout 率

---

### Q35：Worker 的作用是什么？当前实现了什么？

**参考答案：**

`worker.py` 设计为**异步任务消费者**（Stream 队列占位）：

```python
while True:
    await asyncio.sleep(5)
    logger.debug("worker heartbeat | metrics=%s", container.metrics.snapshot())
```

**预期用途：**
- 长时间运行的 Agent 任务（深度调研、批量评测）
- 解耦 HTTP 请求与 Agent 执行（异步回调/WebSocket 推送结果）
- 与 Redis Stream / Celery 集成

当前为占位实现，面试可说明架构预留与后续演进路径。

---

## 12. 常见追问与开放题

### Q36：如何防止 Agent 幻觉（编造商品/订单）？

**参考答案：**

1. **Prompt 约束**：「不编造商品/订单信息；工具失败如实告知」。
2. **工具强制**：检索必须走 `product_search`，返回真实 catalog 数据。
3. **结构化输出**：商品以 `product_cards` 结构化返回，前端渲染卡片而非解析自由文本。
4. **Eval 断言**：`must_not_contain` 违禁商品名；`no_hallucination_on_tool_error`。
5. **Grounding 检查**（可扩展）：answer 中的商品 ID 必须存在于 tool 返回中。

---

### Q37：如果 LLM 不调用工具直接回答怎么办？

**参考答案：**

**现状：** 依赖 Prompt + Mock 规则；Live 模式可能跳过工具。

**改进方案：**
1. **Tool Choice 强制**：特定意图下设 `tool_choice={"type": "function", "function": {"name": "product_search"}}`。
2. **后验校验**：回答含商品描述但 tool_trace 为空 → 拒绝并重试。
3. **Router 前置**：启发式 fork 绕过 LLM 决策，直接调 SearchAgent。
4. **Eval 监控**：`must_call_tool` 失败率告警。

---

### Q38：如何扩展支持新的电商平台或新工具？

**参考答案：**

1. **数据层**：`products.json` 增加 platform 字段。
2. **工具层**：在对应 Agent 的 tools dict 注册新 handler + JSON Schema。
3. **Prompt 层**：`globex.yml` 补充新工具说明。
4. **路由层**：`_parse_intent` 或 `intent_parser` 增加平台关键词。
5. **评测层**：`cases.yaml` 增加回归用例。

**无需改动：** AgentLoop、Orchestrator、AGUI 协议（若返回格式一致）。

---

### Q39：项目有哪些已知局限？如何改进？

**参考答案：**

| 局限 | 改进方向 |
|------|----------|
| Mock Embedding 语义能力弱 | 接入真实 Embedding + Qdrant 向量库 |
| 非真正流式输出 | AgentLoop 内 stream API + 逐 chunk emit |
| task_dispatch 与启发式 fork 双轨 | 统一为 Router 状态机（LangGraph） |
| Cache Key 未含 user_profile | 纳入 profile hash |
| TradeAgent ctx 实例变量 | 改为 contextvars 或 handler 闭包注入 |
| Worker 未实现队列消费 | Redis Stream + 异步任务状态机 |
| 无 reranker | 接入 `reranker_url` 配置的重排服务 |

---

### Q40：对比 LangChain / LangGraph / AutoGen，本项目的设计取舍？

**参考答案：**

| 框架 | 特点 | 本项目取舍 |
|------|------|------------|
| LangChain | 链式组合、生态丰富 | 自研 AgentLoop，更轻量、可控 |
| LangGraph | 状态图、checkpoint | 主路径用 asyncio + SessionRegistry 持久化 |
| AutoGen | 多 Agent 对话 | Supervisor-Worker 但非 Agent 间自由对话 |

**自研原因：**
- 面试/简历项目需展示底层理解
- 跨境电商领域定制（三塔检索、AGUI、Eval）与框架解耦
- 避免框架版本升级风险

**可迁移性：** AgentLoop ≈ ReAct Agent；Orchestrator ≈ Supervisor；fork ≈ Send/Parallel 节点。

---

## 13. 面试速记卡片

### 一句话架构
> DDD 洋葱四层 + DI 容器 + 三 Agent（Main/Search/Trade）+ ReAct Loop + 混合检索 + AGUI WebSocket + YAML Eval

### 核心数据流
```
用户消息 → Orchestrator → MainAgent.handle
  → [fork?] SearchAgent/TradeAgent 并行或串行
  → AgentLoop: LLM ↔ Tools ↔ ContextCompressor
  → AgentResult → HTTP + AGUI WebSocket → 前端
```

### 必背数字
- 混合检索权重：0.45 / 0.30 / 0.25（semantic/fulltext/tags）
- 主 Agent max_iterations：12；子 Agent：6
- 上下文 breakpoint：4000 tokens（估算）
- 工具超时：15s；熔断：5 次失败 / 30s 恢复
- 缓存 TTL：300s

### 必背文件路径
| 模块 | 路径 |
|------|------|
| ReAct 循环 | `app/application/agents/agent_loop.py` |
| 主 Agent | `app/application/agents/main_agent.py` |
| 混合检索 | `app/infrastructure/search/hybrid_engine.py` |
| 三塔编码 | `app/infrastructure/embedding/encoder.py` |
| 上下文压缩 | `app/infrastructure/context/compressor.py` |
| DI 容器 | `app/composition.py` |
| AGUI 协议 | `app/presentation/agui/events.py` |
| 评测 | `app/eval/runner.py` + `eval/cases.yaml` |
| Prompt | `app/application/prompts/globex.yml` |

### 高频面试题自检清单
- [ ] 能画 DDD 四层架构图
- [ ] 能口述 ReAct 循环每一步
- [ ] 能解释三 Agent 分工与 fork 条件
- [ ] 能写出混合检索打分公式
- [ ] 能说明短期/长期记忆区别与注入方式
- [ ] 能解释 Cache Breakpoint 权衡
- [ ] 能描述 AGUI 事件类型与前后端交互
- [ ] 能设计一条 Eval 用例并说明断言
- [ ] 能列举 3 个防幻觉手段
- [ ] 能说出项目 3 个局限与改进方案

---

*文档生成时间：2026-08-24 | 基于 Globex v2.0 源码*
