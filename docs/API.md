# Globex v3.0 API 文档

> 基础 URL
> - 本地直连：`http://localhost:8000`
> - Vite 开发代理：`http://localhost:5173/api`
> - Docker Nginx：`http://localhost/api`
>
> OpenAPI 交互文档：`http://localhost:8000/docs`

---

## 1. 通用说明

| 属性 | 值 |
|------|-----|
| 协议 | HTTP/1.1 + WebSocket |
| 格式 | JSON / UTF-8 |
| 版本 | 3.0.0 |
| 鉴权 | JWT（`GLOBEX_AUTH_MODE=dev` 时无 token 降级默认用户） |

### 鉴权头

```
Authorization: Bearer <jwt>
X-Locale: zh-CN
X-Currency: CNY
```

dev 模式下可直接调用，user_id 取 `GLOBEX_DEFAULT_USER_ID`。

---

## 2. 平台端点

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查（database / llm_mode / industry） |
| GET | `/metrics` | 指标 JSON 快照 |
| GET | `/metrics/prometheus` | Prometheus 文本格式 |

**GET /health 响应示例**

```json
{
  "status": "ok",
  "llm_mode": "mock",
  "database": "ok",
  "architecture": "ddd-onion + bounded-contexts",
  "contexts": ["advisory", "dataplatform", "..."],
  "auth_mode": "dev",
  "industry_id": "travel_gear"
}
```

---

## 3. 商品咨询（advisory）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/chat` | 同步聊天（核心） |
| GET | `/agents` | Agent 列表 |
| GET | `/cart` | 查询购物车 |
| POST | `/cart/items` | 添加商品 `{product_id, quantity}` |
| DELETE | `/cart/items/{product_id}` | 移除商品 |
| DELETE | `/cart` | 清空购物车 |
| POST | `/cart/checkout` | 结账 `{idempotency_key?}` |
| GET | `/orders` | 订单列表 |
| WS | `/ws/{session_id}` | AGUI 事件流 |

**POST /chat**

```json
// 请求
{ "message": "帮我找旅行背包", "session_id": "可选" }

// 响应
{
  "session_id": "uuid",
  "answer": "...",
  "iterations": 2,
  "product_cards": [{ "title": "...", "price": 299.0, "platform": "amazon" }],
  "tool_trace": [{ "tool": "product_search", "status": "ok" }],
  "metadata": { "routing": "direct", "duration_ms": 35 }
}
```

> `user_id` 不再由请求体传入，身份来自 JWT `sub`。

---

## 4. 数据中台（dataplatform）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/dataplatform/ingest` | 写入 ODS。身份来自 JWT 租户 |
| POST | `/dataplatform/pipeline/run` | ODS→DWD→DWS。DWD 的 `parent_id` 指向 ODS。可选 `async_run` |
| POST | `/dataplatform/synthesize` | 合成对话/商品样本。可选 `async_run` |
| GET | `/dataplatform/sources` | 本租户数据源 |
| GET | `/dataplatform/records?layer=ods` | 分层记录，含 `parent_id` |
| GET | `/dataplatform/export/{layer}` | 下载该层 JSON |
| GET | `/dataplatform/health` | `status` 与 `store`（sql 或 json） |

`async_run=true` 时返回 `202`，正文含 `job_id`。默认 `false`，响应与原先同步契约一致。

---

## 5. 知识平台（knowledge）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/knowledge/assets` | 登记知识资产 |
| GET | `/knowledge/assets` | 本租户资产列表 |
| POST | `/knowledge/assets/{id}/approve` | 审核通过 |
| POST | `/knowledge/assets/{id}/vectorize` | 向量化。查询参数 `async_run=true` 时返回 `202` |

---

## 6. 素材生成（creative）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/creative/generate` | 文案生成（含 A/B 变体），响应含 `mode`，并写入历史 |
| GET | `/creative/copies` | 本租户文案历史 |
| POST | `/creative/compliance-check` | 品牌合规校验 |

---

## 7. 员工考核（assessment）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/assessment/sessions` | 创建考核会话 |
| GET | `/assessment/sessions` | 本租户会话列表 |
| POST | `/assessment/sessions/{id}/simulate` | 模拟客户对话 |
| GET | `/assessment/sessions/{id}/report` | 能力报告（含 `mode`） |

---

## 8. 视频切片（videoclip）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/videoclip/projects` | 创建项目并分析。`async_run=true` 时只落库并入队，返回 `202` |
| GET | `/videoclip/projects` | 本租户项目列表 |
| GET | `/videoclip/projects/{id}` | 项目详情 |
| POST | `/videoclip/projects/{id}/clip` | 生成平台适配切片。可选 `async_run` |

同步创建响应仍含 `analysis_mode`、`transcript_segments`、`highlights`。同步切片响应仍含 `ffmpeg_mode`。

---

## 9. 模型微调（finetune）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/finetune/datasets` | 构建 SFT/DPO 数据集 |
| GET | `/finetune/datasets` | 本租户数据集 |
| POST | `/finetune/jobs` | 启动 LoRA 微调任务。可选 `async_run` |
| GET | `/finetune/jobs` | 本租户任务列表 |
| GET | `/finetune/jobs/{id}` | 任务状态 |
| POST | `/finetune/jobs/{id}/eval-gate` | 重跑 Harness 门禁 |

---

## 10. SDD 效能提升（sdd）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/sdd/runs` | 启动 Spec→Plan→Code→Test→Review。可选 `async_run` |
| GET | `/sdd/runs` | 本租户运行列表 |
| GET | `/sdd/runs/{id}` | 运行详情（含 stage_results） |

同步响应仍含 `run_id`、`status`、`stages_completed`、`mode`。

---

## 10.1 平台任务

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/jobs/{job_id}` | 当前租户的异步任务。其他租户返回 404 |

状态：`pending` → `running` → `completed` 或 `failed`。失败且未超过 `GLOBEX_WORKER_MAX_ATTEMPTS` 时回到 `pending`。

---

## 11. Harness 评测（eval）

> 完整说明见 [HARNESS.md](HARNESS.md)

### 11.1 触发评测

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/eval/run` | 跑当前 suite（async 时返回 job_id） |
| POST | `/eval/run/suite` | 显式跑全套件 |
| POST | `/eval/run/advisory` | 仅 advisory（同步） |
| POST | `/eval/batch` | 批量评测，支持 `case_ids` / `suite_mode` |
| POST | `/eval/jobs` | 创建异步 EvalJob |
| GET | `/eval/jobs` | 任务列表 `?limit=20` |
| GET | `/eval/jobs/{id}` | 任务详情（含 report） |

**POST /eval/jobs 请求体**

```json
{
  "suite": "full",
  "async_run": true,
  "save_report": true,
  "compare_baseline": true
}
```

### 11.2 报告与基线

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/eval/reports/latest` | 最近评测报告 |
| GET | `/eval/reports` | 历史报告摘要 |
| GET | `/eval/reports/{run_id}` | 指定 run 报告 |
| GET | `/eval/baseline?scope=global` | 读取基线（scope 可为 context 名） |
| POST | `/eval/baseline` | 固化基线 `{ "scope": "global", "run_id": null }` |
| GET | `/eval/trend` | 最新报告 vs 基线趋势 |

### 11.3 Finetune 门禁

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/finetune/jobs` | 提交微调（完成后自动 Harness 门禁） |
| POST | `/finetune/jobs/{id}/eval-gate` | 手动重跑门禁 |

### 11.4 CLI 与用例

| 命令 | 说明 |
|------|------|
| `python main.py eval` | full 套件（23 条） |
| `python main.py eval --advisory-only` | 仅 advisory |
| `python main.py eval --suite smoke` | smoke 14 条 |
| `python main.py eval --suite industry` | smoke + 行业扩展 |

用例文件：

- `eval/cases.yaml` — advisory
- `eval/contexts/*.yaml` — 7 个上下文
- `eval/rubrics/*.yaml` — 分上下文 Judge rubric
- `industries/{id}/eval/contexts/*.yaml` — 行业扩展（industry 模式）
- `eval/bulk/*.jsonl` — 批量导入（`GLOBEX_EVAL_BULK_ENABLED=true`）

Suite 模式由 `GLOBEX_EVAL_SUITE=smoke|full|industry` 控制。

---

## 12. 鉴权（auth）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/auth/token` | 签发 JWT（dev 模式） |
| GET | `/auth/me` | 当前用户上下文 |

---

## 13. 统一控制台（console）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/console/overview` | 健康度 + mock/live 比例 + 成本分摊 + 上下文元数据 |
| GET | `/console/quotas` | 租户配额与成本 |
| POST | `/console/scaffold` | 一键派生新 Agent 脚手架 |

**GET /console/overview 关键字段**

```json
{
  "platform": { "llm_mode": "mock", "eval_suite": "full", "industry_id": "travel_gear" },
  "health": { "status": "ok", "database": "ok" },
  "llm_usage_ratio": { "creative": { "mock": 3, "live": 0, "live_pct": 0 } },
  "eval_summary": {
    "pass_rate": 100.0,
    "total": 23,
    "suite_mode": "full",
    "regression": { "regressed": false, "delta_pass_rate": 0.0 }
  },
  "contexts": [{ "name": "creative", "llm_wired": true }]
}
```

前端评测中心：`/console/eval`（触发评测、趋势、用例明细、任务历史）。

---

## 14. 行业配置（industry）

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/industry/list` | 可用行业列表 |
| GET | `/industry/current` | 当前行业摘要 |
| GET | `/industry/ui` | UI 引导（欢迎语/快捷问题） |
| GET | `/industry/{id}` | 指定行业详情 |

---

## 15. WebSocket AGUI 事件

连接：`ws://host/ws/{session_id}?token=<jwt>`

| 事件类型 | 说明 |
|----------|------|
| `agent_status` | Agent 思考/完成状态 |
| `reply_stream` | 流式文本 chunk |
| `product_card/render` | 商品卡片 |
| `tool_call` | 工具调用通知 |
| `done` | 本轮结束 |

---

## 16. 错误码

| HTTP | 含义 |
|------|------|
| 400 | 请求参数/业务校验失败 |
| 401 | JWT 无效或缺失（strict 模式） |
| 404 | 资源不存在 |
| 429 | 限流/配额耗尽 |
| 500 | 内部错误 |

---

*文档更新时间：2026-09-08 | Globex v3.0*
