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

frontend/                   # React 控制台：Chat / Console / Orders / Cart / Login
industries/                 # 行业配置包：travel_gear / apparel / medical / finance
tests/                      # pytest 单测 + 集成 + eval 5/5
docker/                     # Compose 开发与生产编排
```

## 快速开始

```powershell
cd D:\Python_F1\global_ecs_system
pip install -r requirements.txt -r requirements-dev.txt
$env:PYTHONIOENCODING="utf-8"

# 对话
python main.py chat "帮我找一套300元以内、抗造耐摔、不要塑料的旅行装备"

# 评测（5/5）
python main.py eval

# 测试（28 项）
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
| 控制台 | `/console` | 健康度、mock/live 比例、成本分摊、上下文元数据 |
| 订单 | `/orders` | 订单中心 |
| 购物车 | `/cart` | 加购/结账 |

## Mock / Live 双模式

所有外部依赖（LLM、Embedding、ASR、FFmpeg）均支持 `mock` / `live` / `auto`：

```env
GLOBEX_LLM_MODE=mock          # auto | mock | live
GLOBEX_ASR_MODE=mock
GLOBEX_FFMPEG_MODE=mock
GLOBEX_LLM_API_KEY=           # 空 Key 时 auto 降级 mock
```

无 API Key 可完整跑通演示、评测与 pytest。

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
| worker | — | 异步 Worker |

```bash
# 生产 overlay（端口隔离 + 资源限制）
docker compose -f docker/docker-compose.yaml -f docker/docker-compose.prod.yaml up -d --build

# 容器内跑 pytest
docker compose -f docker/docker-compose.yaml --profile test run --rm test

# 手动迁移
docker compose -f docker/docker-compose.yaml --profile migrate run --rm migrate
```

## CI

GitHub Actions（`.github/workflows/ci.yml`）：

- **backend**：Python 3.13 + `pytest -v`
- **frontend**：Node 20 + `npm ci && npm run build`

## 文档

| 文档 | 内容 |
|------|------|
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 分层设计、四大闭环、目录结构 |
| [docs/API.md](docs/API.md) | REST / WebSocket 端点速查 |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | 本地 / Docker / 生产部署 |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | 故障排查手册 |
| [docs/AI_Agent_Interview_QA.md](docs/AI_Agent_Interview_QA.md) | 面试问答（架构考点） |

## 配置

完整变量见 [.env.example](.env.example)，前缀均为 `GLOBEX_`。

## 许可证

内部项目 / 学习用途。
