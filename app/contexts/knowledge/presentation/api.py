"""知识平台上下文 - 表现层路由."""





from fastapi import APIRouter, HTTPException, Query  # 导入路由与异常

from pydantic import BaseModel, Field  # 导入请求模型



from app.contexts.knowledge.application.usecases import (  # 导入应用用例

    ApproveAssetUseCase,

    CreateAssetUseCase,

    ListAssetsUseCase,

    VectorizeAssetUseCase,

)

from app.contexts.knowledge.infrastructure.file_store import JsonFileAssetRepository  # 导入仓储实现





router = APIRouter(prefix="/knowledge", tags=["knowledge"])  # 知识平台路由器

_repo = JsonFileAssetRepository()  # 模块级仓储单例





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

    return AssetResponse(  # 构造响应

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

async def create_asset(req: CreateAssetRequest):

    usecase = CreateAssetUseCase(_repo)  # 构造用例

    try:

        asset = await usecase.execute(  # 执行创建

            title=req.title,

            modality=req.modality,

            content_uri=req.content_uri,

            metadata=req.metadata,

        )

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _to_response(asset)  # 返回响应





# 列出知识资产

@router.get("/assets", response_model=list[AssetResponse])

async def list_assets(modality: str | None = Query(default=None)):

    usecase = ListAssetsUseCase(_repo)  # 构造用例

    assets = await usecase.execute(modality=modality)  # 执行查询

    return [_to_response(a) for a in assets]  # 批量转换





# 审核通过

@router.post("/assets/{asset_id}/approve", response_model=AssetResponse)

async def approve_asset(asset_id: str):

    usecase = ApproveAssetUseCase(_repo)  # 构造用例

    try:

        asset = await usecase.execute(asset_id)  # 执行审核

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _to_response(asset)  # 返回响应





# 模拟向量化

@router.post("/assets/{asset_id}/vectorize", response_model=AssetResponse)

async def vectorize_asset(asset_id: str):

    usecase = VectorizeAssetUseCase(_repo)  # 构造用例

    try:

        asset = await usecase.execute(asset_id)  # 执行向量化

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return _to_response(asset)  # 返回响应
