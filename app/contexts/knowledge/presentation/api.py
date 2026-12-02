"""知识平台上下文 - 表现层路由."""



from fastapi import APIRouter, Depends, HTTPException, Query  # 导入路由与异常

from fastapi.responses import JSONResponse  # 导入 JSON 响应

from pydantic import BaseModel, Field  # 导入请求模型



from app.composition import Container, get_container  # 导入依赖容器

from app.contexts.knowledge.application.usecases import (  # 导入应用用例

    ApproveAssetUseCase,

    CreateAssetUseCase,

    ListAssetsUseCase,

    VectorizeAssetUseCase,

)

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.dependencies import get_auth_context  # 导入鉴权





router = APIRouter(prefix="/knowledge", tags=["knowledge"])  # 知识平台路由器





# 创建资产请求体

class CreateAssetRequest(BaseModel):

    title: str  # 资产标题

    modality: str = Field(description="text | image | video")  # 模态类型

    content_uri: str  # 内容 URI 或路径

    metadata: dict = Field(default_factory=dict)  # 扩展元数据





# 资产响应体

class AssetResponse(BaseModel):

    id: str  # 资产 ID

    title: str  # 标题

    modality: str  # 模态

    content_uri: str  # 内容 URI

    metadata: dict  # 元数据

    version: int  # 版本

    review_status: str  # 审核状态

    vector_id: str | None  # 向量 ID

    created_at: str  # 创建时间

    updated_at: str  # 更新时间





# 领域实体转响应 DTO

def _to_response(asset) -> AssetResponse:

    return AssetResponse(

        id=asset.id,

        title=asset.title,

        modality=asset.modality.value,

        content_uri=asset.content_uri,

        metadata=asset.metadata,

        version=asset.version,

        review_status=asset.review_status.value,

        vector_id=asset.vector_id,

        created_at=asset.created_at,

        updated_at=asset.updated_at,

    )





# 创建知识资产

@router.post("/assets", response_model=AssetResponse)

async def create_asset(

    req: CreateAssetRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    usecase = CreateAssetUseCase(container.bundle.knowledge)  # 构造用例

    try:

        asset = await usecase.execute(

            title=req.title,

            modality=req.modality,

            content_uri=req.content_uri,

            metadata=req.metadata,

            tenant_id=auth_ctx.tenant_id,

        )

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _to_response(asset)  # 返回响应





# 列出知识资产

@router.get("/assets", response_model=list[AssetResponse])

async def list_assets(

    modality: str | None = Query(default=None),

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    usecase = ListAssetsUseCase(container.bundle.knowledge)  # 构造用例

    assets = await usecase.execute(modality=modality, tenant_id=auth_ctx.tenant_id)  # 执行查询

    return [_to_response(item) for item in assets]  # 批量转换





# 审核通过

@router.post("/assets/{asset_id}/approve", response_model=AssetResponse)

async def approve_asset(

    asset_id: str,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    usecase = ApproveAssetUseCase(container.bundle.knowledge)  # 构造用例

    try:

        asset = await usecase.execute(asset_id, tenant_id=auth_ctx.tenant_id)  # 执行审核

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _to_response(asset)  # 返回响应





# 向量化。async_run 使用查询参数，避免空 POST 被要求必须带 JSON

@router.post("/assets/{asset_id}/vectorize")

async def vectorize_asset(

    asset_id: str,

    async_run: bool = Query(default=False),

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    if async_run:  # 异步入队，资产保持已审核直到 Worker 执行

        job = await container.bundle.jobs.enqueue(

            tenant_id=auth_ctx.tenant_id,

            topic="knowledge.vectorize",

            payload={"asset_id": asset_id},

            resource_id=asset_id,

            event_bus=container.event_bus,

        )

        return JSONResponse(status_code=202, content={"job_id": job.id, "status": job.status, "id": asset_id})

    usecase = VectorizeAssetUseCase(container.bundle.knowledge)  # 构造用例

    try:

        asset = await usecase.execute(asset_id, tenant_id=auth_ctx.tenant_id)  # 执行向量化

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _to_response(asset)  # 返回响应
