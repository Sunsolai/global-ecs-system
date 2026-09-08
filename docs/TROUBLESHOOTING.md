# Globex v3.0 故障排查手册

## 1. 快速诊断

```
问题 → curl /health → 确认 llm_mode / database
     → pytest -v 或 python main.py eval
     → 查看 data/logs/*.jsonl 或 docker logs
     → 隔离层级：CLI → API → 前端 → Docker
```

---

## 2. 服务启动

### ImportError / ModuleNotFoundError

```powershell
pip install -r requirements.txt -r requirements-dev.txt
python -c "from app.presentation.asgi import app; print('OK')"
```

pytest 报 `No module named 'app.infra'`：确认从项目根目录运行，或检查 PYTHONPATH 是否被其他 `app` 包覆盖（`tests/conftest.py` 已处理）。

### 端口占用

```powershell
netstat -ano | findstr :8000
$env:GLOBEX_PORT=8001; python main.py serve
```

### Alembic 迁移失败

- `alembic.ini` 必须纯 ASCII（Windows GBK 编码问题）
- 手动执行：`python main.py migrate`
- Docker 多副本：仅 app 服务 `GLOBEX_DB_AUTO_MIGRATE=true`，worker 设 false

---

## 3. LLM 相关

### 回答质量差

```bash
curl http://localhost:8000/health   # 确认 llm_mode
```

| llm_mode | 说明 |
|----------|------|
| mock | 规则引擎，配置 Key 后改 live |
| live | 检查 base_url / model / 配额 |

临时降级：`GLOBEX_LLM_MODE=mock python main.py serve`

### Mock 行为

Mock 引擎位于 `app/infra/llm/client.py`：

| 关键词 | 工具 |
|--------|------|
| 记住 | remember_preference |
| 偏好/之前 | get_preferences |
| 下单/购买 | create_order |
| 其他 | product_search |

### API 401 / 429 / 超时

- 401：检查 `GLOBEX_LLM_API_KEY`
- 429：降低并发；检查 `GLOBEX_RATE_LIMIT_RPM`
- 超时：增大 `GLOBEX_TOOL_TIMEOUT`

---

## 4. 检索与商品

### 搜索无结果

1. 确认 `industries/{industry_id}/catalog/products.json` 存在
2. CLI 测试：`python main.py chat "帮我找旅行背包"`
3. 检查 tool_trace 中 `avoid_materials` 是否过严

### 缓存未更新

- Redis：`docker compose exec redis redis-cli FLUSHDB`
- 内存缓存：重启 app

---

## 5. 前端

### WebSocket 无事件

1. DevTools → Network → WS 确认已连接
2. session_id 与 POST /chat 一致
3. Nginx 检查 `Upgrade` / `Connection` 头（`frontend/nginx.conf`）

| 环境 | WS URL |
|------|--------|
| Vite | `ws://localhost:5173/ws/{session_id}` |
| Docker | `ws://localhost/ws/{session_id}` |

### 构建失败

```bash
cd frontend && rm -rf node_modules && npm install && npm run build
```

---

## 6. 数据库

### SQLite locked

多进程写同一文件时发生。Docker 中 app + worker 共享卷，高并发时可能冲突。生产建议 PostgreSQL。

### 偏好/订单丢失

```bash
ls data/globex.db
docker volume inspect globex-data
```

确认 `GLOBEX_DATA_DIR` 路径与持久化卷正确。

---

## 7. Redis

连接失败时 `CacheBackend` 自动降级内存缓存，核心功能不受影响。

```bash
docker compose exec redis redis-cli ping   # PONG
docker compose exec app env | grep REDIS
```

---

## 8. Agent 执行

### 达到最大迭代

增大 `GLOBEX_MAX_ITERATIONS`（默认 12）和 `GLOBEX_SUB_AGENT_MAX_ITERATIONS`（默认 6）。

### 子 Agent 未触发

检查 `metadata.routing`：parallel_fork / sub_agent_fork / task_dispatch / direct。

---

## 9. 评测与测试

```powershell
python main.py eval                    # full 23 条
python main.py eval --advisory-only    # advisory 快速 gate
python main.py eval --suite smoke      # smoke 14 条
pytest tests/eval/ -v                  # eval 专项
pytest -v                              # 全量 43 项
```

前端评测中心：http://localhost:5173/console/eval

| 检查项 | 常见失败原因 |
|--------|-------------|
| must_call_tool | mock 未触发对应工具 |
| must_not_contain | 回答含禁用词 |
| grounding | 回答无检索依据 / API 缺 vector_id 等 |
| llm_judge | 裁判分数低于阈值（仅显式 `judge_rubric` 时强制） |
| status_code / must_have | 上下文 API 契约不满足 |

Finetune 门禁：`ab_compare.gate_passed=false` 时任务状态为 `blocked`，可 `POST /finetune/jobs/{id}/eval-gate` 重跑。

详见 [HARNESS.md](HARNESS.md)。

---

## 10. Docker

### 容器反复重启

```bash
docker compose -f docker/docker-compose.yaml logs app --tail 50
docker compose -f docker/docker-compose.yaml logs redis --tail 20
```

| 原因 | 解决 |
|------|------|
| Redis 未 ready | 等待 depends_on healthy |
| 迁移冲突 | worker 设 DB_AUTO_MIGRATE=false |
| 旧镜像 | `--build --force-recreate` |

### 前端空白

```bash
curl http://localhost/healthz
curl http://localhost/api/health
docker compose logs frontend --tail 20
```

### 容器内测试

```bash
docker compose -f docker/docker-compose.yaml --profile test run --rm test
```

---

## 11. P3 Live 能力

| 模块 | 配置 | 降级 |
|------|------|------|
| creative/assessment/sdd | `GLOBEX_LLM_MODE` | Live 失败 → Mock |
| videoclip ASR | `GLOBEX_ASR_MODE` | 无 Key → Mock |
| videoclip FFmpeg | `GLOBEX_FFMPEG_MODE` | 无 ffmpeg → Mock |

控制台 `/console/overview` 查看 `llm_usage_ratio` 与 `platform.*_mode`。

---

## 12. 紧急恢复（开发）

```powershell
docker compose -f docker/docker-compose.yaml down -v
Remove-Item data\globex.db* -Force -ErrorAction SilentlyContinue
python main.py migrate
python main.py eval
pytest -v
```

三步全部通过即核心功能正常。

---

## 13. 上报清单

- [ ] `curl /health` 输出
- [ ] `llm_mode` / `industry_id`
- [ ] 复现 message + tool_trace + metadata
- [ ] 部署方式（本地/Docker/CI）
- [ ] Python / Node / Docker 版本

---

*文档更新时间：2026-09-08 | Globex v3.0*
