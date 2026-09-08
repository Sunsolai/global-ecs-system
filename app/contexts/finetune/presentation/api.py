"""模型微调上下文 - 表现层路由."""





from fastapi import APIRouter, HTTPException  # 导入路由与异常

from pydantic import BaseModel, Field  # 导入请求模型



from app.contexts.finetune.application.usecases import BuildDatasetUseCase, GetJobUseCase, SubmitJobUseCase  # 导入用例

from app.contexts.finetune.infrastructure.mock_trainer import (  # 导入基础设施

    JsonDatasetRepository,

    JsonJobRepository,

    MockDatasetBuilder,

    MockLoRATrainer,

)





router = APIRouter(prefix="/finetune", tags=["finetune"])  # 模型微调路由器

_dataset_repo = JsonDatasetRepository()  # 数据集仓储

_job_repo = JsonJobRepository()  # 任务仓储

_builder = MockDatasetBuilder()  # 数据集构建器

_trainer = MockLoRATrainer()  # LoRA 训练器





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





# 构建 SFT/DPO 数据集

@router.post("/datasets")

async def build_dataset(req: BuildDatasetRequest):

    usecase = BuildDatasetUseCase(_builder, _dataset_repo)  # 构造用例

    dataset = await usecase.execute(name=req.name, format=req.format, source_query=req.source_query)  # 执行构建

    return {  # 返回数据集摘要

        "dataset_id": dataset.id,

        "name": dataset.name,

        "format": dataset.format.value,

        "record_count": dataset.record_count,

        "file_path": dataset.file_path,

    }





# 提交 LoRA 微调任务

@router.post("/jobs")

async def submit_job(req: SubmitJobRequest):

    usecase = SubmitJobUseCase(_job_repo, _dataset_repo, _trainer)  # 构造用例

    try:

        job = await usecase.execute(  # 执行提交

            dataset_id=req.dataset_id,

            base_model=req.base_model,

            lora_rank=req.lora_rank,

        )

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {  # 返回任务摘要

        "job_id": job.id,

        "status": job.status.value,

        "metrics": job.metrics,

        "ab_compare": job.ab_compare,

    }





# 查询微调任务详情

@router.get("/jobs/{job_id}")

async def get_job(job_id: str):

    usecase = GetJobUseCase(_job_repo)  # 构造用例

    try:

        job = await usecase.execute(job_id)  # 执行查询

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {  # 返回任务详情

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
