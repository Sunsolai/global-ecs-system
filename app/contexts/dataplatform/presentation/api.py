"""数据中台上下文 - 表现层路由（接入 / 管道 / 合成 / 导出）."""



from fastapi import APIRouter, Depends, HTTPException  # 导入路由与异常

from fastapi.responses import JSONResponse, Response  # 导入响应

from pydantic import BaseModel, Field  # 导入 Pydantic 模型



from app.composition import Container, get_container  # 导入依赖容器

from app.config import settings  # 导入配置

from app.contexts.dataplatform.application.usecases.export_usecase import ExportUseCase  # 导入导出用例

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.dependencies import get_auth_context  # 导入鉴权依赖





router = APIRouter(prefix="/dataplatform", tags=["dataplatform"])  # 数据中台路由器





# 多源接入请求体

class IngestRequest(BaseModel):

    source_name: str  # 数据源名称

    source_type: str = "mock"  # 接入类型，默认 mock

    payloads: list[dict] = Field(default_factory=list)  # 原始数据列表

    config: dict = Field(default_factory=dict)  # 可选接入配置





# 合成数据请求体

class SynthesizeRequest(BaseModel):

    count: int = Field(default=100, ge=1, le=100_000)  # 生成数量

    record_type: str = "dialogue"  # 记录类型：dialogue / product

    async_run: bool = False  # 为真时只入队





# 管道运行请求体

class PipelineRunRequest(BaseModel):

    async_run: bool = False  # 为真时只入队





# 多源接入端点：写入 ODS 原始层

@router.post("/ingest")

async def ingest(

    req: IngestRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    if not req.payloads:  # 空载荷

        raise HTTPException(status_code=400, detail="payloads 不能为空")  # 参数校验

    return await container.bundle.dp_pipeline.ingest(

        auth_ctx,

        source_name=req.source_name,

        source_type=req.source_type,

        payloads=req.payloads,

        config=req.config,

    )  # 返回接入摘要





# 清洗管道端点：ODS → DWD → DWS

@router.post("/pipeline/run")

async def run_pipeline(

    req: PipelineRunRequest | None = None,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    body = req or PipelineRunRequest()  # 允许空请求体

    if body.async_run:  # 异步入队

        job = await container.bundle.jobs.enqueue(

            tenant_id=auth_ctx.tenant_id,

            topic="dataplatform.pipeline",

            payload={},

            resource_id="",

            event_bus=container.event_bus,

        )

        return JSONResponse(status_code=202, content={"job_id": job.id, "status": job.status})

    return await container.bundle.dp_pipeline.run_pipeline(auth_ctx)  # 同步执行管道





# 合成数据端点：批量生成对话/商品样本

@router.post("/synthesize")

async def synthesize(

    req: SynthesizeRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    if req.async_run:  # 异步入队

        job = await container.bundle.jobs.enqueue(

            tenant_id=auth_ctx.tenant_id,

            topic="dataplatform.synthesize",

            payload={"count": req.count, "record_type": req.record_type},

            resource_id="",

            event_bus=container.event_bus,

        )

        return JSONResponse(status_code=202, content={"job_id": job.id, "status": job.status})

    return await container.bundle.dp_synthesize.execute(

        auth_ctx,

        count=req.count,

        record_type=req.record_type,

    )  # 同步合成





# 数据集导出端点：返回可下载 JSON 文件

@router.get("/export/{layer}")

async def export_layer(

    layer: str,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    try:

        data_layer = ExportUseCase.parse_layer(layer)  # 解析层名

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc  # 非法层名

    json_text = await container.bundle.dp_export.export_json(auth_ctx, data_layer)  # 导出 JSON 字符串

    filename = f"dataplatform_{auth_ctx.tenant_id}_{data_layer.value}.json"  # 下载文件名

    return Response(

        content=json_text,  # JSON 正文

        media_type="application/json",  # MIME 类型

        headers={"Content-Disposition": f'attachment; filename="{filename}"'},  # 附件下载

    )





# 数据源列表

@router.get("/sources")

async def list_sources(

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    sources = await container.bundle.dp_sources.list_sources(auth_ctx.tenant_id)  # 本租户数据源

    return {"sources": [item.to_dict() for item in sources]}





# 分层记录列表，含 parent_id 血缘

@router.get("/records")

async def list_records(

    layer: str = "ods",

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    try:

        data_layer = ExportUseCase.parse_layer(layer)  # 解析层名

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc

    records = await container.bundle.dp_records.list_records(auth_ctx.tenant_id, data_layer)  # 本层记录

    return {"layer": data_layer.value, "records": [item.to_dict() for item in records]}





# 健康检查端点

@router.get("/health")

async def health(container: Container = Depends(get_container)):

    alive = await container.db.ping()  # 数据库探活

    return {"status": "ok" if alive else "degraded", "store": settings.context_store}
