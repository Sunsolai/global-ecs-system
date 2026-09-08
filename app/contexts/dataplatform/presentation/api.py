"""数据中台上下文 - 表现层路由（接入 / 管道 / 合成 / 导出）."""



from functools import lru_cache  # 导入缓存装饰器



from fastapi import APIRouter, Depends, HTTPException  # 导入路由与异常

from fastapi.responses import Response  # 导入原始响应（文件下载）

from pydantic import BaseModel, Field  # 导入 Pydantic 模型



from app.contexts.dataplatform.application.usecases.export_usecase import ExportUseCase  # 导入导出用例

from app.contexts.dataplatform.application.usecases.pipeline_usecase import PipelineUseCase  # 导入管道用例

from app.contexts.dataplatform.application.usecases.synthesize_usecase import SynthesizeUseCase  # 导入合成用例

from app.contexts.dataplatform.domain.data_layer import DataLayer  # 导入数据分层枚举

from app.contexts.dataplatform.infrastructure.file_store import (  # 导入基础设施实现

    JsonFileStore,

    MockDataSynthesizer,

    MockQualityScorer,

)

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.dependencies import get_auth_context  # 导入鉴权依赖





router = APIRouter(prefix="/dataplatform", tags=["dataplatform"])  # 数据中台路由器





# 懒加载本地服务（composition 未接线前的自包含工厂）

@lru_cache

def _services() -> tuple[PipelineUseCase, SynthesizeUseCase, ExportUseCase, JsonFileStore]:

    store = JsonFileStore()  # JSON 文件存储

    scorer = MockQualityScorer()  # mock 质量评分

    synthesizer = MockDataSynthesizer()  # mock 合成器

    pipeline = PipelineUseCase(store, store, scorer)  # 管道用例

    synthesize = SynthesizeUseCase(store, store, synthesizer)  # 合成用例

    export = ExportUseCase(store, store)  # 导出用例

    return pipeline, synthesize, export, store  # 返回四元组





# 多源接入请求体

class IngestRequest(BaseModel):

    source_name: str  # 数据源名称

    source_type: str = "mock"  # 接入类型，默认 mock

    payloads: list[dict] = Field(default_factory=list)  # 原始数据列表

    config: dict = Field(default_factory=dict)  # 可选接入配置





# 合成数据请求体

class SynthesizeRequest(BaseModel):

    count: int = Field(default=100, ge=1, le=100_000)  # 生成数量，MVP 上限 10 万

    record_type: str = "dialogue"  # 记录类型：dialogue / product





# 多源接入端点：写入 ODS 原始层

@router.post("/ingest")

async def ingest(

    req: IngestRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

):

    pipeline, _, _, _ = _services()  # 获取管道用例

    if not req.payloads:  # 空载荷

        raise HTTPException(status_code=400, detail="payloads 不能为空")  # 参数校验

    result = await pipeline.ingest(

        auth_ctx,

        source_name=req.source_name,

        source_type=req.source_type,

        payloads=req.payloads,

        config=req.config,

    )

    return result  # 返回接入摘要





# 清洗管道端点：ODS → DWD → DWS

@router.post("/pipeline/run")

async def run_pipeline(auth_ctx: RequestContext = Depends(get_auth_context)):

    pipeline, _, _, _ = _services()  # 获取管道用例

    return await pipeline.run_pipeline(auth_ctx)  # 执行管道





# 合成数据端点：批量生成对话/商品样本

@router.post("/synthesize")

async def synthesize(

    req: SynthesizeRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

):

    _, synthesize_uc, _, _ = _services()  # 获取合成用例

    return await synthesize_uc.execute(

        auth_ctx,

        count=req.count,

        record_type=req.record_type,

    )





# 数据集导出端点：返回可下载 JSON 文件

@router.get("/export/{layer}")

async def export_layer(

    layer: str,

    auth_ctx: RequestContext = Depends(get_auth_context),

):

    _, _, export_uc, _ = _services()  # 获取导出用例

    try:

        data_layer = ExportUseCase.parse_layer(layer)  # 解析层名

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc  # 非法层名



    json_text = await export_uc.export_json(auth_ctx, data_layer)  # 导出 JSON 字符串

    filename = f"dataplatform_{auth_ctx.tenant_id}_{data_layer.value}.json"  # 下载文件名

    return Response(

        content=json_text,  # JSON 正文

        media_type="application/json",  # MIME 类型

        headers={"Content-Disposition": f'attachment; filename="{filename}"'},  # 附件下载

    )





# 健康检查端点：验证 JSON 存储可写

@router.get("/health")

async def health():

    _, _, _, store = _services()  # 获取存储

    return await store.ping()  # 返回探活结果

