"""模型微调上下文 - 领域出站端口."""





from typing import Protocol, runtime_checkable  # 导入协议类型与运行时检查装饰器



from app.contexts.finetune.domain.job import FinetuneDataset, FinetuneJob  # 导入领域实体





# 数据集仓储端口

@runtime_checkable

class DatasetRepository(Protocol):

    """微调数据集持久化端口."""





    async def save_dataset(self, dataset: FinetuneDataset) -> None: ...





    async def get_dataset(self, dataset_id: str, tenant_id: str | None = None) -> FinetuneDataset | None: ...



    async def list_datasets(self, tenant_id: str) -> list[FinetuneDataset]: ...





# 微调任务仓储端口

@runtime_checkable

class JobRepository(Protocol):

    """LoRA 微调任务持久化端口."""





    async def save_job(self, job: FinetuneJob) -> None: ...





    async def get_job(self, job_id: str, tenant_id: str | None = None) -> FinetuneJob | None: ...



    async def list_jobs(self, tenant_id: str) -> list[FinetuneJob]: ...





# 数据集构建端口

@runtime_checkable

class DatasetBuilderPort(Protocol):

    """从数据中台构建 SFT/DPO 数据集端口."""





    async def build(

        self,

        *,

        name: str,

        format: str,

        source_query: str,

    ) -> FinetuneDataset: ...





# LoRA 训练编排端口

@runtime_checkable

class LoRATrainerPort(Protocol):

    """LoRA 微调任务编排端口（MVP mock）."""





    async def submit(self, job: FinetuneJob, dataset: FinetuneDataset) -> FinetuneJob: ...
