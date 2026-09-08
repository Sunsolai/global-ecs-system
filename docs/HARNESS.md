# Harness 企业级评测平台

> Globex v3.0 内置评测底座，位于 `app/infra/harness/`，为 advisory 与 7 个限界上下文提供统一契约测试、回归基线、异步任务与微调发布门禁。

---

## 1. 能力概览

| 能力 | 说明 |
|------|------|
| **多上下文契约测试** | advisory 走 Orchestrator；其余上下文走 ASGI 多步 API（`context_runner.py`） |
| **Suite 模式** | `smoke`（14 条）/ `full`（23 条）/ `industry`（smoke + 行业扩展） |
| **分层基线** | `data/eval_baselines/global/` + 各 context 独立 `baseline.json` |
| **异步 EvalJob** | 长跑套件后台执行，HTTP 立即返回 `job_id` |
| **前端评测中心** | `/console/eval` — 触发、趋势、明细、任务历史 |
| **Finetune 门禁** | 微调完成后自动跑 Harness，`gate_passed=false` 时任务 `blocked` |
| **Rubric / Grounding** | 分上下文 Judge 权重与 API 响应 grounding 检查 |

---

## 2. 用例组织

```
eval/
├── cases.yaml              # advisory（smoke 5 + regression 2）
├── contexts/               # 7 上下文 YAML（每上下文 2~3 条）
│   ├── creative.yaml
│   ├── assessment.yaml
│   ├── sdd.yaml
│   ├── videoclip.yaml
│   ├── dataplatform.yaml
│   ├── knowledge.yaml
│   └── finetune.yaml
├── rubrics/                # 分上下文 Judge rubric 与 mock 权重
├── golden/                 # 人工标注校准集（可选）
└── bulk/                   # JSONL 批量用例（GLOBEX_EVAL_BULK_ENABLED=true）

industries/{id}/eval/contexts/   # 行业扩展用例（industry 模式）
```

### 用例字段

```yaml
id: creative_generate
context: creative
tags: [smoke]           # smoke | regression | industry | bulk
severity: blocker       # blocker | major | minor
path: /creative/generate
json: { product_name: "评测背包" }
expectations:
  status_code: 200
  json:
    must_have: [mode, variants]
    equals: { mode: mock }
  judge_rubric: ""       # 可选，显式启用 Judge
  grounding: auto        # auto | skip
```

---

## 3. CLI

```powershell
python main.py eval                    # full 套件（默认 GLOBEX_EVAL_SUITE=full）
python main.py eval --advisory-only      # 仅 advisory（快速 gate）
python main.py eval --suite smoke        # smoke 14 条
python main.py eval --suite industry     # smoke + 行业扩展
```

---

## 4. REST API

| 方法 | 路径 | 说明 |
|------|------|------|
| POST | `/eval/run` | 触发评测（async 时返回 job_id） |
| POST | `/eval/run/suite` | 显式跑当前配置的 suite |
| POST | `/eval/run/advisory` | 仅 advisory（同步） |
| POST | `/eval/batch` | 批量评测，支持 `case_ids` / `suite_mode` |
| POST | `/eval/jobs` | 创建异步 EvalJob |
| GET | `/eval/jobs` | 任务列表 |
| GET | `/eval/jobs/{id}` | 任务详情（含 report） |
| GET | `/eval/reports/latest` | 最新报告 |
| GET | `/eval/reports` | 历史报告摘要 |
| GET | `/eval/reports/{run_id}` | 指定 run 报告 |
| GET | `/eval/baseline?scope=global` | 读取基线 |
| POST | `/eval/baseline` | 固化基线（`scope` + 可选 `run_id`） |
| GET | `/eval/trend` | 最新报告 vs 基线趋势 |

### 创建异步任务

```json
POST /eval/jobs
{
  "suite": "full",
  "async_run": true,
  "save_report": true,
  "compare_baseline": true
}
```

### Finetune 门禁

微调任务提交后自动触发 Harness（`GLOBEX_EVAL_GATE_ENABLED=true`）：

```json
POST /finetune/jobs
// 响应 ab_compare 示例
{
  "baseline_pass_rate": 100.0,
  "candidate_pass_rate": 100.0,
  "advisory_pass_rate": 100.0,
  "delta": 0.0,
  "regressed": false,
  "harness_run_id": "20260908T120000Z",
  "gate_passed": true
}
```

手动重跑：`POST /finetune/jobs/{id}/eval-gate`

---

## 5. 配置项

| 变量 | 默认 | 说明 |
|------|------|------|
| `GLOBEX_EVAL_SUITE` | full | smoke / full / industry |
| `GLOBEX_EVAL_PARALLELISM` | 1 | 契约用例并发度（advisory 仍串行） |
| `GLOBEX_EVAL_JOB_ASYNC` | true | 长跑套件是否异步 Job |
| `GLOBEX_EVAL_GATE_ENABLED` | true | 微调完成后是否跑门禁 |
| `GLOBEX_EVAL_GATE_MIN_PASS_RATE` | 95.0 | 门禁最低通过率（%） |
| `GLOBEX_EVAL_GATE_SUITE` | smoke | 门禁使用的套件 |
| `GLOBEX_EVAL_BULK_ENABLED` | false | 是否加载 eval/bulk/*.jsonl |
| `GLOBEX_EVAL_BASELINE_DIR` | ./data/eval_baselines | 基线目录 |
| `GLOBEX_EVAL_REPORT_DIR` | ./data/eval_reports | 报告目录 |
| `GLOBEX_EVAL_JOB_DIR` | ./data/eval_jobs | EvalJob 目录 |

---

## 6. 鉴权与审计

- `dev` 模式：评测 API 降级放行
- `strict` 模式：`POST /eval/run*` 需 `eval:run`；`POST /eval/baseline` 需 `eval:admin`
- 审计事件：`eval.job.created`、`eval.run.sync`、`eval.baseline.saved`（写入 `data/logs/audit.jsonl`）

---

## 7. 存储布局

```
data/
├── eval_reports/
│   ├── latest.json
│   └── {run_id}.json
├── eval_baselines/
│   ├── global/baseline.json
│   ├── advisory/baseline.json
│   └── .../
├── eval_jobs/
│   └── {job_id}.json
└── eval_baselines/runs/
    └── {run_id}.json
```

---

## 8. 测试

```powershell
pytest tests/eval/ -v     # 17 项 eval 专项
pytest -v                 # 全量 43 项
```

CI（`.github/workflows/ci.yml`）含 advisory smoke gate；nightly（`eval-nightly.yml`）跑 full 套件并上传报告 artifact。

---

## 9. 模块索引

| 文件 | 职责 |
|------|------|
| `runner.py` | EvalRunner 调度、并发、metrics |
| `suite_loader.py` | 用例合并与 suite 过滤 |
| `schema.py` | 用例校验 |
| `context_runner.py` | ASGI 多步 API 执行 |
| `response_checks.py` | HTTP 契约断言 |
| `baseline.py` | 分层基线与趋势对比 |
| `job_store.py` / `job_runner.py` | 异步 EvalJob |
| `eval_gate.py` | Finetune 发布门禁 |
| `rubric_registry.py` | 分上下文 Rubric |
| `grounding.py` | advisory + API grounding |
| `judge.py` | LLM-as-Judge mock/live |
| `api.py` | REST 路由 |
| `authz.py` | RBAC 依赖 |

---

*文档更新时间：2026-09-08 | Globex v3.0*
