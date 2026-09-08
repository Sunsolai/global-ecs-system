# Globex v3.0 部署文档

## 1. 部署方式概览

| 方式 | 场景 | 命令 |
|------|------|------|
| CLI | 快速验证 Agent | `python main.py chat / eval` |
| 本地分离 | 前后端联调 | `serve` + `npm run dev` |
| Docker Compose | 全栈一键启动 | `docker compose up` |
| Docker 生产 | 线上部署 | base + prod overlay |
| GitHub Actions | CI | push 触发 pytest + build |

---

## 2. 环境要求

| 组件 | 版本 |
|------|------|
| Python | 3.13+（3.11 兼容） |
| Node.js | 20+ |
| Docker | 20.10+ |
| Docker Compose | v2+ |

```bash
pip install -r requirements.txt -r requirements-dev.txt
```

---

## 3. 本地开发

### 3.1 后端

```powershell
cd D:\Python_F1\global_ecs_system
cp .env.example .env
$env:PYTHONIOENCODING="utf-8"
python main.py migrate        # 首次或 schema 变更后
python main.py serve          # :8000
```

### 3.2 前端

```bash
cd frontend
npm install
cp .env.example .env          # VITE_API_BASE=/api
npm run dev                   # :5173
```

### 3.3 测试

```powershell
pytest -v                     # 43 项
python main.py eval           # full 套件 23/23
python main.py eval --suite smoke
cd frontend && npm run build
```

---

## 4. 环境变量

复制 `.env.example` 并按需修改。所有变量前缀 `GLOBEX_`。

### 4.1 核心变量

| 变量 | 默认 | 说明 |
|------|------|------|
| `GLOBEX_LLM_API_KEY` | 空 | 空则 mock |
| `GLOBEX_LLM_MODE` | auto | auto / mock / live |
| `GLOBEX_DB_URL` | sqlite+aiosqlite:///./data/globex.db | 支持 PostgreSQL |
| `GLOBEX_REDIS_URL` | 空 | 空则内存缓存 |
| `GLOBEX_AUTH_MODE` | dev | dev / strict |
| `GLOBEX_INDUSTRY_ID` | travel_gear | 行业包 id |

### 4.2 P3 Live 能力

| 变量 | 说明 |
|------|------|
| `GLOBEX_ASR_MODE` | videoclip ASR：auto / mock / live |
| `GLOBEX_FFMPEG_MODE` | 视频切片：auto / mock / live |
| `GLOBEX_ASR_MODEL` | Whisper 模型名 |

### 4.3 数据库迁移

| 变量 | 说明 |
|------|------|
| `GLOBEX_DB_AUTO_MIGRATE` | 启动时自动迁移（多副本部署设 false） |

手动迁移：`python main.py migrate`

---

## 5. Docker Compose

### 5.1 开发/全栈

```bash
cp .env.example .env
docker compose -f docker/docker-compose.yaml up --build
```

| 服务 | 端口 | 说明 |
|------|------|------|
| frontend | 80 | Nginx + 静态前端 |
| app | 8000 | FastAPI |
| redis | 6379 | 缓存 |
| worker | — | 后台 Worker |

访问 http://localhost

### 5.2 生产 overlay

```bash
docker compose \
  -f docker/docker-compose.yaml \
  -f docker/docker-compose.prod.yaml \
  up -d --build
```

特性：
- 后端/Redis 不暴露宿主机端口（frontend 默认 `:8080`）
- CPU/内存限制 + 日志轮转
- named volume 持久化 SQLite 与 Redis

### 5.3 可选 Profile

```bash
# 容器内 pytest
docker compose -f docker/docker-compose.yaml --profile test run --rm test

# 手动迁移
docker compose -f docker/docker-compose.yaml --profile migrate run --rm migrate
```

---

## 6. PostgreSQL（生产可选）

1. 取消 `requirements.txt` 中 `asyncpg` / `psycopg` 注释并安装
2. 设置连接串：

```env
GLOBEX_DB_URL=postgresql+asyncpg://globex:globex@postgres:5432/globex
```

3. 多副本部署：`GLOBEX_DB_AUTO_MIGRATE=false`，发布流程执行 `python main.py migrate`

---

## 7. 健康检查

```bash
curl http://localhost:8000/health
curl http://localhost:8000/metrics
curl http://localhost/healthz          # 前端 Nginx
curl http://localhost/api/health       # 经反代
```

---

## 8. CI/CD（GitHub Actions）

`.github/workflows/ci.yml` 在 push/PR 时执行：

1. **backend job**：Python 3.13 → `pip install` → `pytest -v`
2. **frontend job**：Node 20 → `npm ci` → `npm run build`

初始化 git 后 push 到 GitHub 即可启用。

---

## 9. 生产检查清单

- [ ] 更换 `GLOBEX_JWT_SECRET`
- [ ] 设置 `GLOBEX_AUTH_MODE=strict`
- [ ] 配置 `GLOBEX_LLM_API_KEY` 与 `GLOBEX_LLM_MODE=live`
- [ ] 确认 `GLOBEX_CORS_ORIGINS` 为实际域名
- [ ] 多副本关闭 `GLOBEX_DB_AUTO_MIGRATE`
- [ ] Redis 持久化卷已挂载
- [ ] 日志/指标采集已接入（Prometheus `/metrics/prometheus`）

---

## 10. 回滚与重置

```bash
# 开发环境完全重置
docker compose -f docker/docker-compose.yaml down -v
Remove-Item data\globex.db* -Force    # Windows
docker compose -f docker/docker-compose.yaml up --build
```

> `-v` 会删除 Docker 卷，生产慎用。

---

*文档更新时间：2026-09-08 | Globex v3.0*
