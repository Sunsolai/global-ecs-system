# Globex v3.0 — 跨境电商 AI Agent 平台

一个底座 + 十个限界上下文的 DDD 洋葱架构平台，覆盖商品咨询、数据中台、知识平台、素材生成、员工考核、视频切片、模型微调、SDD 效能提升与 AI Infra 统一控制台。

## 四大业务闭环

| 闭环 | 路径 | 说明 |
|------|------|------|
| **① 商品咨询闭环** | `knowledge` → `advisory` RAG → 检索 → 购物车 → 下单 | 用户自然语言购物，多轮记忆，关税/多币种，AGUI 实时推送 |
| **② 数据智能闭环** | `dataplatform` → `assessment` / `finetune` | 合成/清洗对话数据 → AI 考核新人 → LoRA 微调 → 模型 A/B |
| **③ 知识供给闭环** | `knowledge` 纳管 → `infra/rag` 切分嵌入 → `advisory` 召回 | 多模态知识入库，混合检索 + grounding，支撑咨询回答 |
| **④ 内容生产闭环** | `creative` + `videoclip` + `sdd` | 运营文案/合规校验、视频 ASR+亮点切片、规格驱动开发流水线 |

共享底座 `app/infra/` 提供鉴权、持久化、治理、可观测、Harness 评测、行业配置包等能力，十个上下文按同一 DDD 四层模板对称扩展。

## 架构概览

```
app/
├── infra/                  # ⑩ AI Infra 底座（LLM/RAG/治理/鉴权/评测…）
├── contexts/               # 八个业务限界上下文（各含 domain/application/infrastructure/presentation）
│   ├── advisory/           # ① 商品咨询（纵向样板）
│   ├── dataplatform/       # ② 数据中台
│   ├── knowledge/          # ③ 知识平台
│   ├── creative/           # ④ 素材生成
│   ├── assessment/         # ⑤ 员工考核
│   ├── videoclip/          # ⑥ 视频切片
│   ├── finetune/           # ⑦ 模型微调
│   └── sdd/                # ⑧ SDD 效能提升
├── presentation/asgi.py    # 全局 ASGI 根，挂载全部 Router
├── composition.py          # 依赖注入容器
└── cli.py                  # chat / serve / eval / migrate

frontend/                   # React 控制台：交易、评测，以及数据中台/知识/素材/考核/视频/微调/SDD
industries/                 # 行业配置包：travel_gear / apparel / medical / finance
tests/                      # pytest 43 项（unit + integration + eval）
docker/                     # Compose 开发与生产编排
eval/                       # Harness 用例：cases.yaml + contexts/ + rubrics/ + golden/
```

## 快速开始

```powershell
cd D:\Python_F1\global_ecs_system
pip install -r requirements.txt -r requirements-dev.txt
$env:PYTHONIOENCODING="utf-8"

# 对话
python main.py chat "帮我找一套300元以内、抗造耐摔、不要塑料的旅行装备"

# 评测（Harness）
python main.py eval                      # full 套件（23 条）
python main.py eval --advisory-only      # 仅 advisory（快速 gate）
python main.py eval --suite smoke        # smoke 14 条

# 测试（43 项）
pytest -v

# API 服务
python main.py serve
```

浏览器访问 http://localhost:8000/docs 查看 OpenAPI；前端开发见下文。

## 前端控制台

```powershell
# 终端 1：后端
python main.py serve

# 终端 2：前端
cd frontend
npm install
npm run dev
```

| 页面 | 路径 | 功能 |
|------|------|------|
| 登录 | `/login` | JWT 鉴权（dev 模式可跳过） |
| 聊天 | `/chat` | 商品咨询 + ToolTrace + 商品卡片 |
| 控制台 | `/console` | 健康度、mock/live 比例、成本分摊、评测摘要 |
| 评测中心 | `/console/eval` | 触发 smoke/full/advisory/industry、趋势、用例明细、任务历史 |
| 订单 | `/orders` | 订单中心 |
| 购物车 | `/cart` | 加购/结账 |
| 数据中台 | `/data` | 接入、清洗、血缘、导出、异步合成 |
| 知识平台 | `/knowledge` | 登记、审核、向量化 |
| 素材生成 | `/creative` | 文案、合规、历史 |
| 员工考核 | `/assessment` | 模拟对话与能力报告 |
| 视频切片 | `/video` | 转写、亮点、平台切片 |
| 模型微调 | `/finetune` | 数据集与 LoRA 任务 |
| SDD | `/sdd` | 规格驱动五阶段流水线 |

## Mock / Live 双模式

所有外部依赖（LLM、Embedding、ASR、FFmpeg）均支持 `mock` / `live` / `auto`：

```env
GLOBEX_LLM_MODE=mock          # auto | mock | live
GLOBEX_ASR_MODE=mock
GLOBEX_FFMPEG_MODE=mock
GLOBEX_LLM_API_KEY=           # 空 Key 时 auto 降级 mock
```

无 API Key 可完整跑通演示、评测与 pytest。

## Harness 企业级评测

内置评测底座 `app/infra/harness/`，支持多上下文契约测试、分层回归基线、异步 EvalJob 与 Finetune 发布门禁。

| 模式 | 用例数 | 说明 |
|------|--------|------|
| `smoke` | 14 | CI 快速 gate |
| `full` | 23 | advisory 7 + 7 上下文 16 |
| `industry` | smoke + 行业扩展 | 含 `industries/{id}/eval/contexts/` |

```powershell
python main.py eval --suite full
curl -X POST http://localhost:8000/eval/jobs -H "Content-Type: application/json" -d "{\"suite\":\"smoke\"}"
```

详见 [docs/HARNESS.md](docs/HARNESS.md)。

## 行业配置包

切换行业只需修改 `.env` 并重启：

```env
GLOBEX_INDUSTRY_ID=travel_gear   # apparel | medical | finance
GLOBEX_INDUSTRY_DIR=./industries
```

每个行业包含独立商品目录、知识文档、Prompt、评测用例与 UI 引导。

## Docker 部署

```bash
cp .env.example .env
docker compose -f docker/docker-compose.yaml up --build
```

| 服务 | 端口 | 说明 |
|------|------|------|
| frontend | 80 | Nginx 静态资源 + `/api` / `/ws` 反代 |
| app | 8000 | FastAPI 后端 |
| redis | 6379 | 缓存 / 事件总线 |
| worker | — | 消费 `platform_jobs`：数据管道、合成、向量化、视频、微调、SDD |

```bash
# 生产 overlay（端口隔离 + 资源限制）
docker compose -f docker/docker-compose.yaml -f docker/docker-compose.prod.yaml up -d --build

# 容器内跑 pytest
docker compose -f docker/docker-compose.yaml --profile test run --rm test

# 手动迁移
docker compose -f docker/docker-compose.yaml --profile migrate run --rm migrate
```

## CI

GitHub Actions：

- **backend**（`.github/workflows/ci.yml`）：Python 3.13 + `pytest -v` + advisory smoke gate
- **frontend**：Node 20 + `npm ci && npm run build`
- **eval nightly**（`.github/workflows/eval-nightly.yml`）：full 套件 + 报告 artifact

## 文档

| 文档 | 内容 |
|------|------|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 分层设计、四大闭环、目录结构 |
| [docs/API.md](docs/API.md) | REST / WebSocket 端点速查 |
| [docs/HARNESS.md](docs/HARNESS.md) | Harness 评测平台（suite/基线/Job/门禁） |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | 本地 / Docker / 生产部署 |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | 故障排查手册 |
| [docs/AI_Agent_Interview_QA.md](docs/AI_Agent_Interview_QA.md) | 面试问答（架构考点） |

## 配置

完整变量见 [.env.example](.env.example)，前缀均为 `GLOBEX_`。

| 变量 | 默认 | 说明 |
|------|------|------|
| `GLOBEX_EVAL_SUITE` | `full` | `smoke` / `full` / `industry` |
| `GLOBEX_EVAL_PARALLELISM` | `4` | 契约用例并行度（advisory 串行） |
| `GLOBEX_EVAL_JOB_ASYNC` | `true` | `/eval/run` 异步返回 job_id |
| `GLOBEX_EVAL_GATE_ENABLED` | `true` | Finetune 完成后 Harness 门禁 |
| `GLOBEX_EVAL_GATE_SUITE` | `smoke` | 门禁使用的套件 |
| `GLOBEX_EVAL_BULK_ENABLED` | `false` | 启用 `eval/bulk/*.jsonl` 导入 |
| `GLOBEX_CONTEXT_STORE` | `sql` | 非商品咨询上下文仓储：`sql` 或 `json` |
| `GLOBEX_DATAPLATFORM_SCORER` | `mock` | 数据质量分：`mock` 或 `rule` |
| `GLOBEX_WORKER_MAX_ATTEMPTS` | `3` | 异步任务失败重试上限 |
| `GLOBEX_WORKER_POLL_INTERVAL` | `1.0` | Worker 轮询间隔（秒） |

## 许可证

内部项目 / 学习用途。
