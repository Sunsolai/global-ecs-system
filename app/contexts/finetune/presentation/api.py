"""模型微调上下文 - 表现层路由."""

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.composition import Container, get_container
from app.config import settings
from app.contexts.finetune.application.usecases import BuildDatasetUseCase, GetJobUseCase, SubmitJobUseCase
from app.contexts.finetune.infrastructure.mock_trainer import (
    JsonDatasetRepository,
    JsonJobRepository,
    MockDatasetBuilder,
    MockLoRATrainer,
)
from app.infra.harness.eval_gate import apply_finetune_eval_gate, rerun_finetune_eval_gate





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
async def submit_job(req: SubmitJobRequest, container: Container = Depends(get_container)):
    usecase = SubmitJobUseCase(_job_repo, _dataset_repo, _trainer)
    try:
        job = await usecase.execute(
            dataset_id=req.dataset_id,
            base_model=req.base_model,
            lora_rank=req.lora_rank,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if settings.eval_gate_enabled:
        job = await apply_finetune_eval_gate(container, job)
        await _job_repo.save_job(job)

    return {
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


@router.post("/jobs/{job_id}/eval-gate")
async def rerun_eval_gate(job_id: str, container: Container = Depends(get_container)):
    usecase = GetJobUseCase(_job_repo)
    try:
        job = await usecase.execute(job_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    job = await rerun_finetune_eval_gate(container, job)
    await _job_repo.save_job(job)
    return {
        "job_id": job.id,
        "status": job.status.value,
        "ab_compare": job.ab_compare,
    }
