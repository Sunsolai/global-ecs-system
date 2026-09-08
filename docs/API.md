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
| POST | `/dataplatform/ingest` | 数据接入 |
| POST | `/dataplatform/clean` | 清洗管道 |
| GET | `/dataplatform/datasets` | 数据集列表 |
| POST | `/dataplatform/synthesize` | 合成对话/商品数据 |

---

## 5. 知识平台（knowledge）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/knowledge/assets` | 上传/注册知识资产 |
| GET | `/knowledge/assets` | 资产列表 |
| POST | `/knowledge/index` | 切分向量化入库 |
| GET | `/knowledge/search` | 知识检索 |

---

## 6. 素材生成（creative）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/creative/generate` | 文案生成（含 A/B 变体），响应含 `mode` |
| POST | `/creative/compliance-check` | 品牌合规校验 |

---

## 7. 员工考核（assessment）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/assessment/sessions` | 创建考核会话 |
| POST | `/assessment/sessions/{id}/simulate` | 模拟客户对话 |
| GET | `/assessment/sessions/{id}/report` | 能力报告（含 `mode`） |

---

## 8. 视频切片（videoclip）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/videoclip/projects` | 创建项目（ASR + 亮点检测），响应含 `analysis_mode` |
| POST | `/videoclip/projects/{id}/clip` | 生成平台适配切片，响应含 `ffmpeg_mode` |

---

## 9. 模型微调（finetune）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/finetune/datasets` | 构建 SFT/DPO 数据集 |
| POST | `/finetune/jobs` | 启动 LoRA 微调任务 |
| GET | `/finetune/jobs/{id}` | 任务状态 |

---

## 10. SDD 效能提升（sdd）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/sdd/runs` | 启动 Spec→Plan→Code→Test→Review 流水线 |
| GET | `/sdd/runs/{id}` | 运行详情（含 stage_results） |

---

## 11. Harness 评测（eval）

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/eval/run` | 批量运行 eval/cases.yaml |
| GET | `/eval/reports/latest` | 最近评测报告 |

CLI 等价：

- `python main.py eval` — 全套件（advisory 5 + 7 上下文，共 14 条）
- `python main.py eval --advisory-only` — 仅 advisory 5 条
- `POST /eval/run` / `POST /eval/run/suite` — 全套件 API
- `POST /eval/run/advisory` — 仅 advisory API

用例文件：

- `eval/cases.yaml` — advisory 商品咨询
- `eval/contexts/*.yaml` — 其余 7 个上下文（creative / assessment / sdd / videoclip / dataplatform / knowledge / finetune）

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
  "platform": { "llm_mode": "mock", "asr_mode": "mock", "industry_id": "travel_gear" },
  "health": { "status": "ok", "database": "ok" },
  "llm_usage_ratio": { "creative": { "mock": 3, "live": 0, "live_pct": 0 } },
  "cost_by_tenant": {},
  "contexts": [{ "name": "creative", "llm_wired": true, "live_features": ["copy"] }]
}
```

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
