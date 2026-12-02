"""模型微调上下文 - 表现层路由."""



from fastapi import APIRouter, Depends, HTTPException  # 导入路由与异常

from fastapi.responses import JSONResponse  # 导入 JSON 响应

from pydantic import BaseModel, Field  # 导入请求模型



from app.composition import Container, get_container  # 导入依赖容器

from app.config import settings  # 导入配置

from app.contexts.finetune.application.usecases import BuildDatasetUseCase, GetJobUseCase, SubmitJobUseCase  # 导入用例

from app.contexts.finetune.infrastructure.mock_trainer import MockDatasetBuilder, MockLoRATrainer  # 导入 mock 训练器

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.harness.eval_gate import apply_finetune_eval_gate, rerun_finetune_eval_gate  # 导入门禁

from app.infra.security.dependencies import get_auth_context  # 导入鉴权





router = APIRouter(prefix="/finetune", tags=["finetune"])  # 模型微调路由器





# 构建数据集请求体

class BuildDatasetRequest(BaseModel):

    name: str  # 数据集名称

    format: str = Field(default="sft", description="sft | dpo")  # 格式

    source_query: str = Field(default="sales_dialogues WHERE quality > 0.8")  # 来源查询





# 提交任务请求体

class SubmitJobRequest(BaseModel):

    dataset_id: str  # 数据集 ID

    base_model: str = Field(default="qwen2.5-7b")  # 基座模型

    lora_rank: int = Field(default=8)  # LoRA 秩

    async_run: bool = False  # 为真时只入队





def _job_body(job) -> dict:

    return {

        "job_id": job.id,

        "dataset_id": job.dataset_id,

        "base_model": job.base_model,

        "lora_rank": job.lora_rank,

        "status": job.status.value,

        "metrics": job.metrics,

        "ab_compare": job.ab_compare,

        "created_at": job.created_at,

        "completed_at": job.completed_at,

    }





# 构建 SFT/DPO 数据集

@router.post("/datasets")

async def build_dataset(

    req: BuildDatasetRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    usecase = BuildDatasetUseCase(MockDatasetBuilder(), container.bundle.finetune_datasets)  # 用例

    dataset = await usecase.execute(

        name=req.name,

        format=req.format,

        source_query=req.source_query,

        tenant_id=auth_ctx.tenant_id,

    )

    return {

        "dataset_id": dataset.id,

        "name": dataset.name,

        "format": dataset.format.value,

        "record_count": dataset.record_count,

        "file_path": dataset.file_path,

    }





# 数据集列表

@router.get("/datasets")

async def list_datasets(

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    datasets = await container.bundle.finetune_datasets.list_datasets(auth_ctx.tenant_id)  # 本租户数据集

    return {

        "datasets": [

            {

                "dataset_id": item.id,

                "name": item.name,

                "format": item.format.value,

                "record_count": item.record_count,

                "file_path": item.file_path,

            }

            for item in datasets

        ]

    }





# 提交 LoRA 微调任务

@router.post("/jobs")

async def submit_job(

    req: SubmitJobRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    usecase = SubmitJobUseCase(

        container.bundle.finetune_jobs,

        container.bundle.finetune_datasets,

        MockLoRATrainer(),

    )

    try:

        if req.async_run:  # 保存 pending 任务后入队

            job = await usecase.execute(

                dataset_id=req.dataset_id,

                base_model=req.base_model,

                lora_rank=req.lora_rank,

                tenant_id=auth_ctx.tenant_id,

                defer=True,

            )

            queued = await container.bundle.jobs.enqueue(

                tenant_id=auth_ctx.tenant_id,

                topic="finetune.job",

                payload={"job_id": job.id},

                resource_id=job.id,

                event_bus=container.event_bus,

            )

            return JSONResponse(status_code=202, content={"job_id": queued.id, "status": queued.status, "finetune_job_id": job.id})

        job = await usecase.execute(

            dataset_id=req.dataset_id,

            base_model=req.base_model,

            lora_rank=req.lora_rank,

            tenant_id=auth_ctx.tenant_id,

        )

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if settings.eval_gate_enabled:  # 同步路径保持原门禁

        job = await apply_finetune_eval_gate(container, job)

        await container.bundle.finetune_jobs.save_job(job)

    return {

        "job_id": job.id,

        "status": job.status.value,

        "metrics": job.metrics,

        "ab_compare": job.ab_compare,

    }





# 任务列表

@router.get("/jobs")

async def list_jobs(

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    jobs = await container.bundle.finetune_jobs.list_jobs(auth_ctx.tenant_id)  # 本租户任务

    return {"jobs": [_job_body(item) for item in jobs]}





# 查询微调任务详情

@router.get("/jobs/{job_id}")

async def get_job(

    job_id: str,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    usecase = GetJobUseCase(container.bundle.finetune_jobs)  # 用例

    try:

        job = await usecase.execute(job_id, tenant_id=auth_ctx.tenant_id)  # 执行查询

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return _job_body(job)





# 重跑门禁

@router.post("/jobs/{job_id}/eval-gate")

async def rerun_eval_gate(

    job_id: str,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    usecase = GetJobUseCase(container.bundle.finetune_jobs)  # 用例

    try:

        job = await usecase.execute(job_id, tenant_id=auth_ctx.tenant_id)

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    job = await rerun_finetune_eval_gate(container, job)  # 重跑

    await container.bundle.finetune_jobs.save_job(job)  # 持久化

    return {

        "job_id": job.id,

        "status": job.status.value,

        "ab_compare": job.ab_compare,

    }
