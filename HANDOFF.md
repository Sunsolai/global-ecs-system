# Globex 跨境电商 Agent 平台 — 任务交接文档

> 本文档用于在新的对话上下文中接续开发。请先完整阅读，再开始动手。
> 项目路径：`D:\Python_F1\global_ecs_system`
> 交接时间：2026-09-08

---

## 一、项目背景与总目标

### 需求来源

用户提供了一份视频逐字稿（原文件：`C:\Users\Cherish Fun\Desktop\Agent的项目该如何准备.md`，主题「Agent 的项目该如何准备」），要求把视频中提到的**全部项目内容补全到本项目中，形成闭环**。

### 两条硬性约束

1. **保持现有项目架构设计**（DDD 洋葱架构），不随意推翻重写。
2. **按企业级跨境电商标准补全**：原有代码中的组件、模块、数据库若未达企业级设计，需改造为企业级设计。

### 目标形态：一个底座 + 十个限界上下文

视频要求交付的十个项目，映射为本项目的限界上下文（Bounded Context）：

| 编号 | 项目 | 目标目录 | 说明 |
|---|---|---|---|
| ① | 商品咨询（含 RAG 知识库） | `app/contexts/advisory/` | **已有代码基础**，作为纵向样板 |
| ② | 自建数据中台（含数据清洗） | `app/contexts/dataplatform/` | 为 ⑤ ⑦ 供数 |
| ③ | 知识平台（多模态文本/视频/图片） | `app/contexts/knowledge/` | 为 ① 的 RAG 供料 |
| ④ | 素材生成（运营文案、宣传图） | `app/contexts/creative/` | |
| ⑤ | 员工考核（销售对话考核新人） | `app/contexts/assessment/` | 数据取自 ② |
| ⑥ | 视频切片（AI 生成视频片段） | `app/contexts/videoclip/` | |
| ⑦ | 模型微调（高质量数据 RAG 演进） | `app/contexts/finetune/` | |
| ⑧ | SDD 效能提升 | `app/contexts/sdd/` | |
| ⑨ | Harness 底座 | `app/infra/harness/` | 归入底座而非独立上下文 |
| ⑩ | AI Infra 基础设施 | `app/infra/` | **十个项目共用的底座** |

### 已确认的推进策略（用户已批准，勿擅自更改）

- **纵向切片**：先把底座 `app/infra/` + 项目① 商品咨询做成**完整可验证的闭环样板**，交付用户验收认可后，其余九个上下文按同一模板快速复制。
- **企业级硬化计划吸收进底座**：鉴权、SQLAlchemy + Alembic、治理、可观测、测试 CI 等，一次做进 `app/infra/`，十个项目共享收益。
- **`app/` 重构为 `app/contexts/advisory/`**：四层结构原封不动平移，只改 import 路径，让十个上下文完全对称。
- **通用能力上提到 `app/infra/`**（此前曾命名为 `app/platform/`，因 `platform` 与 Python 标准库同名，已改名为 `infra`）。
- 用户已授权**可以修改** `sqlite_repo.py`、`routes.py` 等既有文件的签名以换取更干净的重构。

---

## 二、当前架构与目录结构

```
D:\Python_F1\global_ecs_system\
├── app\
│   ├── cli.py                      # CLI 入口：chat / serve / eval / migrate
│   ├── composition.py              # 依赖注入容器（API 与 Worker 共享）
│   ├── config.py                   # Pydantic Settings，env 前缀 GLOBEX_
│   ├── worker.py                   # 异步 Worker
│   │
│   ├── infra\                      # ⑩ AI Infra 底座：十个上下文共用的技术能力
│   │   ├── context.py              # ✅ RequestContext + contextvars 全链路传递
│   │   ├── ports.py                # ✅ 平台级技术端口：CachePort / LLMPort / TracePort
│   │   ├── persistence\            # ✅ B2 已完成
│   │   │   ├── base.py             #   共享 MetaData + 约束命名约定 + 审计字段混入
│   │   │   ├── engine.py           #   Database 门面：异步引擎 + 方言适配连接池
│   │   │   ├── uow.py              #   Unit of Work + 环境事务探测
│   │   │   └── migrator.py         #   Alembic 编程式入口
│   │   ├── agentcore\loop.py       # ReAct 执行循环（AgentLoop）
│   │   ├── agui\                   # AGUI 协议事件 + WebSocket 连接管理
│   │   ├── cache\backend.py        # Redis / 内存双模缓存
│   │   ├── embedding\encoder.py    # 向量编码（live / mock 双实现）
│   │   ├── harness\                # ⑨ 评测底座（runner + api）
│   │   ├── llm\client.py           # LLM 客户端（live / mock 双实现）
│   │   ├── memory\compressor.py    # 上下文压缩（Cache Breakpoint）
│   │   ├── observability\logger.py # TraceLogger + MetricsCollector
│   │   ├── governance\             # ⚠️ 空目录，待 B3 填充
│   │   ├── messaging\              # ⚠️ 空目录，待 B7 填充
│   │   ├── rag\                    # ⚠️ 空目录，待 B6 填充
│   │   ├── registry\               # ⚠️ 空目录，待 B7 填充
│   │   └── security\               # ⚠️ 空目录，待 B5 填充
│   │
│   ├── contexts\advisory\          # ① 商品咨询上下文（DDD 四层）
│   │   ├── domain\                 # 领域层：无外部依赖
│   │   │   ├── ports.py            # ✅ 领域出站端口（Protocol）
│   │   │   ├── order.py            #   订单实体 + 状态机
│   │   │   ├── preference.py       #   用户偏好实体
│   │   │   ├── product.py          #   商品 + Money 值对象
│   │   │   ├── session.py          #   SessionState / ShoppingContext
│   │   │   └── tariff.py           #   关税策略（⚠️ 尚未接入下单流程）
│   │   ├── application\
│   │   │   ├── agents\             #   MainAgent / SearchAgent / TradeAgent
│   │   │   │                       #   Orchestrator / SessionRegistry
│   │   │   ├── usecases\           #   CatalogSearchUseCase / OrderUseCases
│   │   │   └── prompts\globex.yml  #   Prompt 模板
│   │   ├── infrastructure\
│   │   │   ├── persistence\        # ✅ B2：models.py + repositories.py
│   │   │   └── search\hybrid_engine.py  # 混合检索（语义+全文+标签）
│   │   └── presentation\api.py     #   APIRouter：/chat /session /ws
│   │
│   └── presentation\asgi.py        # 全局 ASGI 根：挂载各上下文 router + lifespan
│
├── migrations\                     # ✅ B2：Alembic
│   ├── env.py
│   ├── script.py.mako
│   └── versions\0001_initial_schema.py
├── alembic.ini                     # ⚠️ 必须保持纯 ASCII（见「已知坑」）
├── main.py                         # 顶层入口，转发到 app.cli
├── requirements.txt
├── .env.example
├── Dockerfile / docker\docker-compose.yaml
├── eval\cases.yaml                 # 评测用例（5 条）
├── knowledge\travel_gear_insights.md  # ⚠️ 存在但从未被任何代码引用，待 B6/C 接入
├── docs\                           # ARCHITECTURE / API / DEPLOYMENT / TROUBLESHOOTING / 面试QA
├── frontend\                       # React + Vite + TS，仅单页 ChatPage
└── globex\                         # ⚠️ 遗留玩具目录，待 H 阶段删除
```

### 架构分层规则（务必遵守）

依赖方向严格单向：`presentation → application → domain`，`infrastructure` 实现 `domain` 定义的端口。

- **`domain/`** 不得 import `application` / `infrastructure` / `infra`（`infra/context.py` 除外，因 `RequestContext` 是纯数据结构）。
- **`application/`** 只依赖 `domain/ports.py` 中的 `Protocol` 抽象，**禁止**直接 import `infrastructure` 下的具体实现。B1 阶段已修复此违规，勿回退。
- **`infra/`** 是跨上下文共享的技术底座，不含任何业务语义。
- 新增上下文时复制 `contexts/advisory/` 的四层骨架。

---

## 三、已完成工作详解

### 阶段 A — 结构重排（已完成）

- 建立 `app/infra/` 与 `app/contexts/` 骨架。
- 原 `app/{domain,application,infrastructure,presentation}` 四层平移到 `app/contexts/advisory/`，通用技术能力上提到 `app/infra/`。
- `presentation/routes.py` 创建 FastAPI app 的模式，改为 `app/presentation/asgi.py` 作为全局根、按上下文挂载 `APIRouter`。
- 修正全部 import、`composition.py`、`cli.py`；验证 `chat` / `eval` / `serve` 均可跑。

### 阶段 B1 — 底座核心架构修正（已完成）

**1. RequestContext 全链路贯穿**（`app/infra/context.py`）

不可变 dataclass，字段：`trace_id` / `tenant_id` / `user_id` / `session_id` / `roles` / `locale` / `currency` / `shipping_country`。提供 `has_role()`、`derive()`、以及基于 `ContextVar` 的 `current_context()` / `bind_context()` / `use_context()`。

`Orchestrator.run(ctx, message)` 用 `use_context(ctx)` 绑定，下游 Agent 工具通过 `current_context()` 读取身份，**不再接受 LLM 传入 `user_id`**（此前 LLM 可伪造 `user_id` 越权访问他人偏好与订单，属安全缺陷）。`llm/client.py` 的 mock 响应已同步移除 `user_id` 参数。

**2. 依赖倒置：端口 Protocol 化**（`app/contexts/advisory/domain/ports.py`）

定义 `PreferenceRepository` / `OrderRepository` / `SessionRepository` / `ProductSearchEngine`，均为 `@runtime_checkable Protocol`。应用层改为依赖这些抽象，消除了 `application → infrastructure` 的直接依赖。平台级技术端口另置于 `app/infra/ports.py`（`CachePort` / `LLMPort` / `TracePort`）。

**3. 多租户隔离**

`tenant_id` 进入全部仓储方法签名与数据库主键，数据按租户物理隔离。

**4. 会话可恢复**

`SessionRegistry(sessions_repo)` 内存未命中时回源仓储 `load_session()`，进程重启后多轮对话可延续；缓存键为 `(tenant_id, session_id)`。

**5. 并发安全修复**

`TradeAgent` 原用实例变量 `self._ctx` 保存 `ShoppingContext`，并发请求会串号。改为 `ContextVar` + `set/reset`。

**6. 工具入参过滤**

`AgentLoop._filter_args()` 按工具 schema 声明过滤 LLM 臆造的多余字段，避免 `TypeError`。

### 阶段 B2 — 企业级持久化（已完成，实测通过）

**改造前的问题**：`SQLiteRepository` 是一个装了偏好、订单、会话三种聚合的 God Object，每个方法各自 `aiosqlite.connect()` 开一条连接，无事务边界、无连接池、无迁移、金额用 `REAL` 存储。该文件**已删除**。

**平台持久化内核** `app/infra/persistence/`：

- `base.py` — 共享 `MetaData` 携带约束命名约定（保证 Alembic 自动生成在各方言下命名稳定，也让 SQLite 的批量 ALTER 可用）；`TimestampMixin` 提供 `created_at` / `updated_at` 审计字段。
- `engine.py` — `Database` 门面按方言分流：PostgreSQL 走 `QueuePool` 并应用 `pool_size` / `max_overflow` / `pool_recycle`；SQLite 沿用驱动默认池，但逐连接开启 `WAL` / `foreign_keys=ON` / `synchronous=NORMAL` / `busy_timeout`（缓解 app 与 worker 共享卷的并发写锁冲突）。另含 `to_sync_url()` 异步转同步 URL、`ping()` 探活、`dispose()` 释放池。
- `uow.py` — **Unit of Work**。仓储不硬绑会话，通过 `ContextVar` 探测环境事务：在 `UnitOfWork` 作用域内则加入既有事务、由工作单元统一提交；不在作用域内则 `transactional_session()` 开一次自治事务。这样跨聚合写入保证原子性，单个仓储调用又无需调用方强制包事务。
- `migrator.py` — Alembic 编程式入口。迁移走同步驱动（异步对 Alembic 无收益且易踩嵌套事件循环），通过 `asyncio.to_thread()` 包装避免阻塞事件循环。日志中的连接串密码已掩码。

**上下文仓储** `app/contexts/advisory/infrastructure/persistence/`：

- `models.py` — `PreferenceModel` / `OrderModel` / `SessionModel`，租户隔离主键 + 审计字段 + 复合索引。订单金额改用 `Numeric(18,4)`（浮点存钱是隐患，实测 `1234.5678` 写入读回无损）。`placed_at` 为业务时间，区别于审计时间。
- `repositories.py` — 拆成 `SqlPreferenceRepository` / `SqlOrderRepository` / `SqlSessionRepository` 三个独立仓储，各自实现对应领域端口，用 `session.merge()` 实现跨方言的 upsert 语义。

**Alembic 接线**：`migrations/env.py` 从 `GLOBEX_DB_URL` 派生连接串并自动转同步驱动；`render_as_batch` 在 SQLite 下开启。初始迁移 `0001_initial_schema.py` 建三表三索引。新增 `python main.py migrate` 命令；多副本部署时设 `GLOBEX_DB_AUTO_MIGRATE=false` 由发布流程执行，Docker 中 worker 已关闭自动迁移避免与 app 抢跑。

**顺带完成**：`/health` 端点真实探活数据库（不可用返回 `degraded`）；ASGI lifespan 关闭时 `container.dispose()` 释放连接池。

**B2 实测结果**（验证脚本已按惯例删除）：

```
alembic 版本: 0001
表: [alembic_version, orders, preferences, sessions]
索引: [ix_orders_tenant_status, ix_orders_tenant_user, ix_sessions_tenant_user]
journal_mode: wal | foreign_keys: 1
端口契约 runtime_checkable: preferences/orders/sessions 全部 True
审计字段: created_at 不变 True | updated_at 前进 True
工作单元回滚: 回滚后订单数 0 | 回滚后偏好 {}
工作单元提交: 提交后订单数 1 | 偏好 {'a': {'b': 'c'}}
自治事务: 无 UoW 时写入可见 True
金额精度: 写入 1234.5678 读回 1234.5678
URL 转换: sqlite+aiosqlite→sqlite | postgresql+asyncpg→postgresql+psycopg
health: status ok, database ok | chat: 5 cards | eval: 5/5 (100%)
```

**因 B1 做了依赖倒置，B2 整个换掉持久化实现，应用层一行未改。**

---

## 四、项目代码风格约定（必须遵守）

1. **注释语言**：全部中文。模块首行 docstring；每个 import 行尾注释说明用途；每个类/函数上方一行中文说明；关键语句行尾中文注释。
2. **空行风格**：`app/` 下的 Python 文件**每条语句之间空一行**（这是既有风格，看起来稀疏但请保持一致）。
   - **例外**：`migrations/env.py`、`migrations/script.py.mako`、`migrations/versions/*.py` 属 Alembic 模板文件，保持标准 Python 紧凑风格。
3. **换行符**：CRLF。新建/修改文件后需归一化，PowerShell 命令见下。
4. **编码**：UTF-8 无 BOM。
5. **配置项**：新增配置加到 `app/config.py` 的 `Settings`，env 前缀 `GLOBEX_`，同步更新 `.env.example`。
6. **双实现原则**：所有外部依赖（LLM、Embedding、ffmpeg 等）都要有 `live` + `mock` 双实现，无 API Key 时项目必须能完整跑通。这是现有 `llm/client.py`、`embedding/encoder.py` 的既定模式。
7. **回复用户用简体中文**。
8. **不要主动执行 git 提交**，除非用户明确要求。（注：当前目录**不是** git 仓库。）

### 换行符归一化命令

```powershell
$files = @("app\path\to\file.py")
foreach ($f in $files) {
  $t = [IO.File]::ReadAllText((Resolve-Path $f), [Text.Encoding]::UTF8)
  $t = $t -replace "`r`n","`n" -replace "`n","`r`n"
  [IO.File]::WriteAllText((Resolve-Path $f), $t, (New-Object Text.UTF8Encoding $false))
}
```

---

## 五、常用命令与验证方式

```powershell
cd D:\Python_F1\global_ecs_system
$env:PYTHONIOENCODING="utf-8"          # Windows 中文环境必须设置，否则输出乱码/报错

python main.py chat "帮我找一套300元以内、抗造耐摔、不要塑料的旅行装备"
python main.py eval                     # 期望 5/5，通过率 100%
python main.py serve                    # 启动 API（默认 :8000）
python main.py migrate                  # 仅执行数据库迁移

python -m alembic revision --autogenerate -m "xxx" --rev-id 000N   # 生成迁移
python -m alembic upgrade head

python -c "import compileall,sys; sys.exit(0 if compileall.compile_dir('app', quiet=1) else 1)"

Remove-Item "data\globex.db*" -Force    # 重置数据库（验证前建议清库，避免遗留数据污染断言）
```

### 验收习惯（沿用前序阶段做法）

每个阶段完成后，在项目根写一个临时验证脚本 `_verify_xx.py`，用 `TestClient` 做端到端回归 + 针对本阶段能力的专项断言，打印中文分节结果；**确认通过后删除该脚本**，不留在仓库里。验证前先清库。

### 环境现状

- Python 3.13（`D:\Python313`），Windows 10，PowerShell。
- 已安装：`sqlalchemy 2.0.51`、`alembic 1.18.5`、`greenlet`、`aiosqlite`、fastapi、pydantic 等。
- **未安装**：`asyncpg`、`psycopg`（PostgreSQL 可选驱动，在 `requirements.txt` 中被注释）。切 PG 时取消注释安装即可，代码路径无需改动。
- LLM 无 API Key，运行在 `mock` 模式。

---

## 六、已知坑（踩过，勿重复）

1. **`alembic.ini` 必须保持纯 ASCII**。Alembic 用系统 locale 编码读取该文件，中文 Windows 是 GBK，写中文注释会直接 `UnicodeDecodeError` 崩溃。该文件注释因此是英文的，与项目其余部分的中文风格不一致，是被迫的妥协——请勿"修正"。
2. **验证脚本前先清库**。B2 验证时 UoW 回滚断言曾被上一轮遗留数据污染（同一租户 ID 复用），误判为失败。
3. **PowerShell 下 `python xxx 2>&1` 会把 stderr 当异常渲染**，输出里混入 `NativeCommandError` 红字，这是 PowerShell 的显示行为而非程序错误，注意区分。Alembic 的 `INFO` 日志走 stderr，属正常。
4. **FastAPI `app.routes` 中的 `_IncludedRouter`**：挂载的 router 在 `app.routes` 里是懒表示，肉眼看不到 `/chat` 等具体路径，不代表未注册。用 `TestClient` 实际请求验证。
5. **不要把目录命名为 `platform`**：与 Python 标准库 `platform` 模块同名，已因此改名为 `infra`。
6. **`app/infra/harness/runner.py` 中 `cases_path` 用 `parents[3]` 定位 `eval/cases.yaml`**，目录层级变动时需同步调整。

---

## 七、剩余任务清单

> 顺序即建议执行顺序。B3~B8 是底座，C 是项目①闭环，**C-验收是里程碑**，需交付用户认可后再做 D 系列复制。

### Task B3 — `app/infra/governance/` 工程治理【下一个任务，进行中】

**现状**：`app/infra/governance/` 是空目录（只有 `__init__.py`）。`app/config.py` 中 `rate_limit_rpm=60`、`retry_max_attempts=3`、`circuit_breaker_threshold=5`、`circuit_breaker_timeout=30.0`、`tool_timeout=15.0` 五个配置项**从未被任何代码读取**，是死配置。

**要做**：
- 限流器：令牌桶/滑动窗口，支持 **per-tenant / per-user / 全局** 多维度（`globex/governance/rate_limiter.py` 里是全局单维玩具实现）。
- 重试：指数退避 + **抖动（jitter）**，可重试异常白名单判定（区分 429/5xx/超时 与 4xx 不可重试）。
- 熔断器：关闭/开启/**半开探测**三态，半开需限流探测配额。
- 超时：统一封装，接入工具调用（`tool_timeout`）。
- 配额：按租户的调用量/成本配额。
- **接入点**：`app/infra/llm/client.py` 的 LLM 调用、`app/infra/agentcore/loop.py` 的工具调用。
- 参考 `globex/governance/` 下的 `rate_limiter.py` / `retry.py` / `circuit_breaker.py`，按企业级重写（勿直接复制）。

**验收**：限流触发可观测、熔断三态可切换、重试有抖动、超时生效；`chat`/`eval` 回归不退化。

### Task B4 — `app/infra/observability/` 可观测性

**现状**：`logger.py` 有 `TraceLogger` + `MetricsCollector`，但埋点不全，无 Prometheus 导出，无成本核算。

**要做**：Metrics 全链路埋点、`tool_call` 追踪、`trace_id` 贯穿日志与指标、token 消耗与成本核算、Prometheus 导出端点、结构化日志（JSON）。

### Task B5 — `app/infra/security/` 安全与鉴权

**现状**：空目录。`user_id` 目前由请求体明文传入，无任何鉴权。

**要做**：JWT 鉴权、WebSocket 连接鉴权、`user_id` 从 `token.sub` 解析（写入 `RequestContext`）、RBAC（用 `RequestContext.roles` + `has_role()`）、租户隔离校验、审计日志、dev 模式开关（无 token 时降级为默认租户，保证本地开发体验）。

### Task B6 — `app/infra/rag/` 通用 RAG 引擎

**现状**：`app/infra/rag/` 空目录。`knowledge/travel_gear_insights.md` 存在但**从未被任何代码引用**。`embedding/encoder.py` 的 live 模式未真接入三塔编码。

**要做**：通用 RAG 引擎（切分 / 嵌入 / 向量库 / 混合检索 / 重排）；`embed_live` 真接入；**缓存 key 必须包含用户画像**（当前 `catalog_search.py` 的缓存 key 已含 `tenant_id` + `currency`，但混入用户画像的检索结果仍可能串号）。

### Task B7 — `agentcore` + `registry` + `messaging` + `agui`

**现状**：`registry/`、`messaging/` 为空目录。AGUI 事件中 `tool_call` / `error` 未闭环，流式为伪流式。

**要做**：Agent 基类与工具契约标准化、**Agent 注册表**（⑩ AI Infra 的"统一管理"收口）、Redis Stream 事件总线、`tool_call` / `error` 事件真实 emit、真流式输出。

### Task B8 — `app/infra/harness/` 评测底座（项目⑨）

**现状**：`runner.py` + `api.py` 已有基础，规则较简单（`must_call_tool` 之类）。

**要做**：LLM-as-Judge、grounding 检查（回答是否有检索依据）、回归基线与趋势对比、批量评测 API 与报告产出。

### Task C — 项目① 商品咨询闭环

**要做两块**：
1. **接入 RAG 知识库**：把 `knowledge/` 真正接进商品咨询链路（依赖 B6）。
2. **跨境电商核心域补全**：多币种汇率换算、**关税接入下单流程**（`domain/tariff.py` 已存在但从未被调用）、运费与税费计算、SKU 与库存、购物车、`OrderLine` 订单明细、**下单幂等**、收货地址、物流与清关。

### Task C-验收 —— 【里程碑，需用户确认】

纵向样板完成（底座 + 项目① 完整闭环）。**必须交付用户验收认可后**，才开始复制其余九个上下文。

### Task D 系列 — 复制其余九个上下文

按 `contexts/advisory/` 的四层模板逐个建设：

- **D② `contexts/dataplatform/`**：多源接入、清洗管道、质量评分、分层建模（ODS/DWD/DWS）、合成千万级对话与商品数据、数据集导出（为 ⑤ ⑦ 供数）。
- **D③ `contexts/knowledge/`**：多模态素材（文本/图片/视频）统一纳管、版本与审核、切分向量化入库、知识图谱、为 ① 的 RAG 供料。
- **D④ `contexts/creative/`**：商品文案/宣传图/营销文案多模板生成、品牌词典与合规校验、A/B 文案、人工复核工作流。
- **D⑤ `contexts/assessment/`**：从数据中台提取真实销售对话 → 自动出题、AI 扮客户模拟对话、多维评分 Rubric、能力画像与成长报告。
- **D⑥ `contexts/videoclip/`**：转写与分镜、亮点检测、自动切片与字幕、多平台发布规格适配（ffmpeg live + mock 双实现）。
- **D⑦ `contexts/finetune/`**：从数据中台构建 SFT/DPO 数据集、LoRA 微调任务编排、版本管理、与基座模型 A/B 评测对比。
- **D⑧ `contexts/sdd/`**：规格驱动开发流水线（Spec → 计划 → 代码 → 测试 → 评审）、Agent 脚手架生成、效能度量看板。
- **D⑩ AI Infra 收口**：Agent 注册中心与编排、多租户配额与成本分摊、统一控制台、一键派生新 Agent 脚手架。

### Task E — 生态闭环：行业配置包化

当前旅行装备相关逻辑硬编码在检索引擎与 Prompt 中，需外部化为行业配置包，支持换行业即用（服装 / 书包 / 医疗 / 金融）。

### Task F — 前端

**现状**：`frontend/` 仅有单页 `ChatPage`。

**要做**：路由与登录、十项目统一控制台、订单中心、购物车、i18n 多语言多币种、`tool_trace` 可视化、错误边界。

### Task G — 测试与 CI

**现状**：**零测试**，无 `tests/` 目录，无 CI。

**要做**：pytest 单测 + 集成测试（注意：项目已有"临时验证脚本用后即删"的习惯，G 阶段要把这些沉淀为正式测试）、各上下文评测用例、GitHub Actions 流水线。

### Task H — 收尾

- 删除 `globex/` 遗留目录（其中有价值的治理能力已在 B3 企业级重写后迁入 `app/infra/governance/`）。
- Docker 多服务编排完善。
- `README.md` 与 `docs/` 全量重写（含四大闭环叙事）。

---

## 八、新对话的建议开场

把本文件作为上下文提供给新对话，并说明：

> 请阅读 `HANDOFF.md` 了解项目背景与已完成工作，然后继续执行 **Task B3（`app/infra/governance/` 工程治理）**。
> 遵守文档「四、项目代码风格约定」与「六、已知坑」，完成后按「五、验收习惯」做验证并删除临时脚本。

建议在新对话中重建 TODO 列表，条目直接取自本文第七节（B3 / B4 / B5 / B6 / B7 / B8 / C / C-验收 / D② / D③ / D④ / D⑤ / D⑥ / D⑦ / D⑧ / D⑩ / E / F / G / H，共 20 项）。
