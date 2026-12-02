# Globex v3.0 架构文档

## 1. 项目定位

**Globex** 是面向跨境电商场景的 AI Agent 平台，采用 **DDD 洋葱架构 + 多限界上下文**，将视频课程中的十个 Agent 项目收敛为「一个共享底座 + 八个业务上下文 + Harness 评测 + 统一控制台」。

| 属性 | 说明 |
|------|------|
| 后端 | FastAPI 3.x + SQLAlchemy 2.x + Alembic |
| 前端 | React 18 + Vite + TypeScript + React Router |
| 持久化 | SQLite（开发）/ PostgreSQL（生产可选） |
| 缓存 | Redis（可选，无则内存降级） |
| LLM | OpenAI 兼容 API，mock/live 双实现 |
| 通信 | REST + WebSocket（AGUI 事件协议） |

---

## 2. 四大业务闭环

### 闭环 ① 商品咨询

```
用户 → /chat → Orchestrator → MainAgent
         ↓                        ↓
    WebSocket AGUI          SearchAgent / TradeAgent
         ↓                        ↓
    商品卡片/状态            HybridSearch + RAG + 购物车/下单
```

- **入口**：`app/contexts/advisory/`
- **关键能力**：三 Agent 编排、混合检索、RAG grounding、多币种关税、购物车幂等结账
- **持久化**：preferences / orders / sessions / cart（租户隔离 + Alembic 迁移）

### 闭环 ② 数据智能

```
dataplatform（清洗/合成） → assessment（AI 扮客户考核）
                          → finetune（SFT/DPO 数据集 + LoRA 任务）
```

- **供数**：`dataplatform` 从行业种子生成千万级对话/商品样本
- **消费**：`assessment` 模拟销售对话 + Rubric 评分；`finetune` 编排微调流水线
- **演进**：Harness 回归基线对比微调前后模型

### 闭环 ③ 知识供给

```
knowledge（多模态纳管） → infra/rag（切分/嵌入/混合检索）
                        → advisory CatalogSearch（RAG 增强回答）
```

- **知识源**：`industries/{id}/knowledge/` + 全局 `knowledge/` 兜底
- **引擎**：`app/infra/rag/engine.py`，缓存 key 含 tenant + 用户画像防串号
- **Grounding**：Harness `GroundingChecker` 验证回答有检索依据

### 闭环 ④ 内容生产

```
creative（文案/合规） + videoclip（ASR/亮点/切片） + sdd（Spec→Code 流水线）
```

- **P3 Live 能力**：creative / assessment / sdd 接 `Container.llm`；videoclip Live ASR + FFmpeg
- **降级策略**：Live 失败自动降级 Mock，metrics 打点 `context.llm.calls`
- **控制台**：`/console/overview` 展示 mock/live 比例与成本分摊

---

## 3. 分层与依赖规则

```
presentation → application → domain
infrastructure → 实现 domain/ports.py 中的 Protocol
infra/         → 跨上下文共享的技术底座（无业务语义）
```

| 层 | 允许依赖 | 禁止 |
|----|----------|------|
| `domain/` | 标准库、`infra/context.py` | application / infrastructure |
| `application/` | domain ports（Protocol） | infrastructure 具体实现 |
| `infrastructure/` | domain + infra 端口 | presentation |
| `presentation/` | application + composition | — |

新增上下文：复制 `contexts/advisory/` 四层骨架，在 `asgi.py` 挂载 Router。

---

## 4. 目录结构

```
global_ecs_system/
├── app/
│   ├── infra/                     # AI Infra 底座
│   │   ├── agentcore/             # ReAct 执行循环
│   │   ├── agui/                  # WebSocket 事件协议
│   │   ├── cache/                 # Redis / 内存双模
│   │   ├── embedding/             # 三塔编码
│   │   ├── governance/            # 限流/重试/熔断/配额
│   │   ├── harness/               # 评测：runner/suite/job/gate/rubric
│   │   ├── industry/              # 行业配置包加载
│   │   ├── llm/                   # LLM 客户端 + context_bridge
│   │   ├── observability/         # 日志/指标/成本/Prometheus
│   │   ├── persistence/           # Database + UoW + Alembic
│   │   ├── jobs/                  # platform_jobs、Worker 消费
│   │   ├── rag/                   # 通用 RAG 引擎
│   │   ├── registry/              # Agent 注册表
│   │   ├── security/              # JWT / RBAC / 审计
│   │   └── messaging/             # Redis Stream 事件总线
│   ├── contexts/
│   │   ├── advisory/              # ① 商品咨询
│   │   ├── dataplatform/          # ② 数据中台
│   │   ├── knowledge/             # ③ 知识平台
│   │   ├── creative/              # ④ 素材生成
│   │   ├── assessment/            # ⑤ 员工考核
│   │   ├── videoclip/             # ⑥ 视频切片
│   │   ├── finetune/              # ⑦ 模型微调
│   │   └── sdd/                   # ⑧ SDD
│   ├── presentation/
│   │   ├── asgi.py                # FastAPI 根
│   │   ├── console.py             # 统一控制台
│   │   └── industry_api.py        # 行业包 API
│   ├── composition.py             # DI 容器
│   ├── config.py                  # Pydantic Settings (GLOBEX_)
│   └── cli.py                     # CLI 入口
├── industries/                    # 四行业配置包
├── frontend/                      # React 全栈控制台
├── tests/                         # pytest
├── eval/                          # Harness 用例与 rubric
│   ├── cases.yaml
│   ├── contexts/
│   ├── rubrics/
│   └── golden/
├── migrations/                    # Alembic
└── docker/                        # Compose 编排
```

---

## 5. 共享底座核心组件

### RequestContext 全链路

`app/infra/context.py` 提供不可变 `RequestContext`（trace_id / tenant_id / user_id / session_id / roles / locale / currency），通过 `ContextVar` 贯穿 Agent 工具调用，**禁止 LLM 伪造 user_id**。

### 依赖注入容器

`composition.create_container()` 装配 LLM、Database、Orchestrator、行业包、治理、RAG、鉴权等，API lifespan 与 Worker 共享同一容器工厂。

### 工程治理

`GovernanceHub` 接入 LLM 调用与 Agent 工具：令牌桶限流、指数退避重试、熔断三态、超时封装、租户日配额。

### 可观测性

- 结构化 JSON 日志（trace_id 贯穿）
- MetricsCollector：计数器 + 耗时 + Token 成本
- `/metrics` JSON 快照 + `/metrics/prometheus` 文本导出

### Harness 评测（企业级）

位于 `app/infra/harness/`，详见 [HARNESS.md](HARNESS.md)。

| 组件 | 职责 |
|------|------|
| `EvalRunner` | advisory Orchestrator + 7 上下文 ASGI 契约测试 |
| `suite_loader` + `schema` | 用例合并、校验、smoke/full/industry 过滤 |
| `BaselineStore` | 分层基线（global + per-context）与趋势对比 |
| `EvalJobStore` | 异步任务持久化（`data/eval_jobs/`） |
| `eval_gate` | Finetune 完成后 Harness 发布门禁 |
| `RubricRegistry` | 分上下文 Judge rubric 与 mock 权重 |
| `GroundingChecker` | advisory 检索 grounding + API 响应 grounding |
| `LLMJudge` | mock/live 双实现裁判 |

**用例规模**：smoke 14 / full 23 / industry = smoke + 行业扩展。

**执行路径**：
- advisory（纯 query）→ `Container.orchestrator`
- 其余上下文 → `ContextCaseRunner`（httpx ASGI 多步 API）

**存储**：`data/eval_reports/`、`data/eval_baselines/`、`data/eval_jobs/`

---

## 6. 三 Agent 体系（商品咨询）

| Agent | 职责 | 触发 |
|-------|------|------|
| **MainAgent** | 超级调度，短任务直处理 | 默认 |
| **SearchAgent** | Query Rewriting → 混合召回 | parallel_fork / task_dispatch |
| **TradeAgent** | 购物车/下单/查单 | sub_agent_fork(trade) |

`Orchestrator` 根据意图路由：direct / sub_agent_fork / parallel_fork / task_dispatch。

---

## 6.1 上下文仓储与 Worker

商品咨询继续使用既有订单、购物车与会话表。其余上下文的聚合在迁移 `0003_context_stores` 中按 `(tenant_id, id)` 落库，由 `GLOBEX_CONTEXT_STORE=sql|json` 切换实现。容器 `ContextBundle` 是表现层与 Worker 的共同入口。

长任务默认仍同步返回，以保持 Harness 契约。请求带 `async_run=true`（向量化为查询参数）时写入 `platform_jobs` 并返回 `202`。`app/worker.py` 按 `worker_offsets` 读取事件总线，并扫描仍为 `pending` 的任务。已完成任务再次投递不会重复执行。数据中台 DWD 记录的 `parent_id` 指向来源 ODS 记录。

规格见 [docs/sdd/](sdd/)。

---

## 7. 行业配置包

`app/infra/industry/` 加载 `industries/{id}/`：

```
industries/travel_gear/
├── manifest.yaml
├── catalog/products.json
├── knowledge/
├── prompts/
├── seed/seed.yaml
└── eval/cases.yaml
```

切换 `GLOBEX_INDUSTRY_ID` 即可换行业，无需改代码。

---

## 8. 测试与 CI

| 层级 | 位置 | 覆盖 |
|------|------|------|
| 单元测试 | `tests/unit/` | Context、Config、Metrics |
| 集成测试 | `tests/integration/` | Health、Chat、Cart、Console、P3 上下文 |
| 评测测试 | `tests/eval/` | smoke/full/industry suite（17 项） |
| CI | `.github/workflows/ci.yml` | pytest 43 项 + advisory smoke gate |
| Nightly | `.github/workflows/eval-nightly.yml` | full 套件 + 报告 artifact |

---

## 9. 版本演进

| 版本 | 变化 |
|------|------|
| v1.0 | Skill 架构（已移除） |
| v2.0 | 单上下文 DDD 洋葱 + 三 Agent |
| v3.0 | 十项目多限界上下文 + AI Infra 底座 + 行业包 + Harness 企业级评测 + EvalPage + Finetune 门禁 |

---

*文档更新时间：2026-09-08 | Globex v3.0*
