"""ASGI 组装根 - 创建 FastAPI 应用并挂载各限界上下文路由."""



from contextlib import asynccontextmanager  # 导入异步上下文管理器

import time  # 导入时间模块

import uuid  # 导入 UUID 生成



from fastapi import FastAPI, Request  # 导入 FastAPI 应用类与请求对象

from fastapi.middleware.cors import CORSMiddleware  # 导入 CORS 中间件

from fastapi.responses import PlainTextResponse  # 导入纯文本响应



from app.composition import create_container, get_container, set_container  # 导入容器工厂与全局引用读写

from app.config import settings  # 导入全局配置

from app.contexts.advisory.presentation.api import router as advisory_router  # 导入商品咨询上下文路由

from app.contexts.assessment.presentation.api import router as assessment_router  # 导入员工考核路由

from app.contexts.creative.presentation.api import router as creative_router  # 导入素材生成路由

from app.contexts.dataplatform.presentation.api import router as dataplatform_router  # 导入数据中台路由

from app.contexts.finetune.presentation.api import router as finetune_router  # 导入模型微调路由

from app.contexts.knowledge.presentation.api import router as knowledge_router  # 导入知识平台路由

from app.contexts.sdd.presentation.api import router as sdd_router  # 导入 SDD 路由

from app.contexts.videoclip.presentation.api import router as videoclip_router  # 导入视频切片路由

from app.infra.harness.api import router as harness_router  # 导入 Harness 评测底座路由

from app.infra.jobs.api import router as jobs_router  # 导入平台任务路由

from app.infra.observability.prometheus import render_prometheus  # 导入 Prometheus 渲染

from app.infra.security.routes import router as auth_router  # 导入鉴权路由

from app.presentation.console import router as console_router  # 导入 AI Infra 统一控制台

from app.presentation.industry_api import router as industry_router  # 导入行业配置包 API





# FastAPI 生命周期：启动时装配依赖容器并注册为全局引用

@asynccontextmanager

async def lifespan(app: FastAPI):

    container = await create_container()  # 装配依赖容器

    set_container(container)  # 写入全局引用供各路由读取

    try:

        yield  # 应用运行期间保持容器可用

    finally:

        await container.dispose()  # 关闭时释放数据库连接池等外部资源





app = FastAPI(  # 创建全局 FastAPI 应用实例

    title="Globex Agent Platform",

    description="电商 Agent 体系 - AI Infra 底座 + 多限界上下文",

    version="3.0.0",

    lifespan=lifespan,

)



_cors_origins = [  # 默认允许的 CORS 来源

    "http://localhost:5173",

    "http://localhost:3000",

    "http://127.0.0.1:5173",

    "http://frontend:80",

]

if extra := getattr(settings, "cors_origins", ""):  # 配置中存在额外来源

    _cors_origins.extend(o.strip() for o in extra.split(",") if o.strip())  # 追加并剔除空白项



app.add_middleware(  # 注册 CORS 中间件

    CORSMiddleware,

    allow_origins=_cors_origins,

    allow_credentials=True,

    allow_methods=["*"],

    allow_headers=["*"],

)



app.include_router(advisory_router)  # 挂载 ① 商品咨询上下文路由

app.include_router(dataplatform_router)  # 挂载 ② 数据中台路由

app.include_router(knowledge_router)  # 挂载 ③ 知识平台路由

app.include_router(creative_router)  # 挂载 ④ 素材生成路由

app.include_router(assessment_router)  # 挂载 ⑤ 员工考核路由

app.include_router(videoclip_router)  # 挂载 ⑥ 视频切片路由

app.include_router(finetune_router)  # 挂载 ⑦ 模型微调路由

app.include_router(sdd_router)  # 挂载 ⑧ SDD 路由

app.include_router(harness_router)  # 挂载 ⑨ Harness 评测底座路由

app.include_router(jobs_router)  # 挂载平台异步任务查询

app.include_router(auth_router)  # 挂载鉴权路由

app.include_router(console_router)  # 挂载 ⑩ AI Infra 统一控制台（dev 令牌签发）

app.include_router(industry_router)  # 挂载行业配置包 API





# HTTP 中间件：注入 trace_id 并记录请求耗时

@app.middleware("http")

async def observability_middleware(request: Request, call_next):

    trace_id = request.headers.get("X-Trace-Id") or uuid.uuid4().hex[:16]  # 读取或生成 trace_id

    started = time.monotonic()  # 请求起始时间

    response = await call_next(request)  # 继续处理

    response.headers["X-Trace-Id"] = trace_id  # 回写 trace_id

    try:

        container = get_container()  # 读取容器

        elapsed = time.monotonic() - started  # 耗时秒数

        container.metrics.observe("http.request.latency", elapsed, labels={"path": request.url.path})  # HTTP 延迟

        container.metrics.inc("http.requests.total", labels={"path": request.url.path, "status": str(response.status_code)})  # HTTP 计数

    except RuntimeError:

        pass  # 容器未初始化时跳过（如启动探针）

    return response  # 返回响应





# 健康检查端点：暴露运行模式与已挂载的上下文

@app.get("/health")

async def health():

    container = get_container()  # 获取依赖容器

    db_ok = await container.db.ping()  # 探活数据库连接

    return {  # 返回平台健康状态

        "status": "ok" if db_ok else "degraded",

        "llm_mode": container.llm.mode,

        "database": "ok" if db_ok else "unavailable",

        "architecture": "ddd-onion + bounded-contexts",

        "contexts": [

            "advisory", "dataplatform", "knowledge", "creative",

            "assessment", "videoclip", "finetune", "sdd",

        ],

        "auth_mode": settings.auth_mode,

        "industry_id": settings.industry_id,

        "industry_display": container.industry.display_name,

    }





# 指标快照端点：返回平台级指标收集器 JSON 数据

@app.get("/metrics")

async def metrics():

    return get_container().metrics.snapshot()  # 返回指标收集器快照





# Prometheus 文本格式导出端点

@app.get("/metrics/prometheus", response_class=PlainTextResponse)

async def metrics_prometheus():

    return render_prometheus(get_container().metrics)  # 返回 Prometheus 文本
