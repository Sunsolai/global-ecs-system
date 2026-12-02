# SDD 00 — 企业级全栈补充总览

## 目标

把 Globex 从「仅商品咨询走 SQL、其余上下文走 JSON 文件、Worker 只心跳、前端只有交易与评测页」补成可持久化、可异步执行、可在控制台操作的闭环。

覆盖范围：

- 数据中台、知识、素材、考核、视频、微调、SDD 的聚合进入 SQL，并按租户隔离。
- 长任务可选异步入队，由 Worker 消费；默认同步，保持现有 Harness 契约。
- 前端为上述七个上下文提供可操作页面。

## 非目标

- 不替换商品咨询已有订单、购物车、会话表。
- 不新增强制 RBAC 角色。隔离靠 `RequestContext.tenant_id`，租户不从请求体读取。
- 不把微调数据集文件和视频切片文件本体搬进数据库，SQL 只存元数据与状态。
- 不改变 mock/live 双实现的默认降级：无 API Key 时仍走 mock。

## 同步与异步

长任务 POST 接受 `async_run`，默认 `false`。

- `false`：沿用当前用例，HTTP `200`，响应字段不变。
- `true`：写入 `platform_jobs`（`pending`），发布事件，HTTP `202`，正文含 `job_id` 与 `status=pending`。Worker 执行后把任务改为 `completed` 或 `failed`。

无请求体的向量化接口使用查询参数 `async_run`，避免空 POST 被要求必须带 JSON。

## 租户规则

- 身份来自 JWT；dev 模式无令牌时使用 `GLOBEX_DEFAULT_TENANT_ID`。
- 仓储查询带 `tenant_id`。不匹配则视为不存在。
- 领域实体缺少租户字段时补 `tenant_id`，默认 `"default"`，旧 JSON 文件仍可反序列化。

## 配置

| 变量 | 默认 | 含义 |
| --- | --- | --- |
| `GLOBEX_CONTEXT_STORE` | `sql` | `sql` 或 `json` |
| `GLOBEX_DATAPLATFORM_SCORER` | `mock` | `mock` 或 `rule` |
| `GLOBEX_WORKER_MAX_ATTEMPTS` | `3` | 失败后重新入队的上限 |
| `GLOBEX_WORKER_POLL_INTERVAL` | `1.0` | Worker 轮询秒数 |

## 验收

- 现有 `pytest` 与 Harness 同步用例保持通过。
- 另一租户读不到本租户写入的资产。
- `async_run=true` 时接口本身不跑完任务；调用一次 Worker 消费后状态为 `completed`。
- 重复投递已完成任务不会再次执行处理函数。
- 数据中台 DWD 记录的 `parent_id` 指向来源 ODS 记录。
- 前端七个新页面可完成主操作，刷新后列表仍在。
