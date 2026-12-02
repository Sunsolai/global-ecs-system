"""模型微调上下文 - 应用用例."""





import uuid  # 导入 UUID 生成



from app.contexts.finetune.domain.job import FinetuneDataset, FinetuneJob  # 导入领域实体

from app.contexts.finetune.domain.ports import (  # 导入端口

    DatasetBuilderPort,

    DatasetRepository,

    JobRepository,

    LoRATrainerPort,

)





# 构建数据集用例

class BuildDatasetUseCase:

    """从数据中台查询构建 SFT/DPO 数据集."""





    def __init__(self, builder: DatasetBuilderPort, repo: DatasetRepository) -> None:

        self._builder = builder  # 注入构建器

        self._repo = repo  # 注入仓储





    async def execute(self, *, name: str, format: str, source_query: str, tenant_id: str = "default") -> FinetuneDataset:

        dataset = await self._builder.build(name=name, format=format, source_query=source_query)  # 构建

        dataset.tenant_id = tenant_id  # 写入调用方租户

        await self._repo.save_dataset(dataset)  # 持久化

        return dataset  # 返回实体





# 提交微调任务用例

class SubmitJobUseCase:

    """提交 LoRA 微调任务."""







    def __init__(

        self,

        job_repo: JobRepository,

        dataset_repo: DatasetRepository,

        trainer: LoRATrainerPort,

    ) -> None:

        self._job_repo = job_repo  # 注入任务仓储

        self._dataset_repo = dataset_repo  # 注入数据集仓储

        self._trainer = trainer  # 注入训练器





    async def execute(

        self,

        *,

        dataset_id: str,

        base_model: str,

        lora_rank: int = 8,

        tenant_id: str = "default",

        defer: bool = False,

    ) -> FinetuneJob:

        dataset = await self._dataset_repo.get_dataset(dataset_id, tenant_id=tenant_id)  # 加载数据集

        if dataset is None:

            raise ValueError(f"数据集不存在: {dataset_id}")

        job = FinetuneJob(  # 构造任务

            id=str(uuid.uuid4()),

            dataset_id=dataset_id,

            base_model=base_model,

            lora_rank=lora_rank,

            tenant_id=tenant_id,

        )

        if defer:  # 异步路径只入队，训练交给 Worker

            await self._job_repo.save_job(job)

            return job

        job = await self._trainer.submit(job, dataset)  # 提交训练

        await self._job_repo.save_job(job)  # 持久化

        return job  # 返回实体



    async def run_pending(self, job_id: str, tenant_id: str) -> FinetuneJob:

        job = await self._job_repo.get_job(job_id, tenant_id=tenant_id)  # 加载任务

        if job is None:

            raise ValueError(f"任务不存在: {job_id}")

        if job.status.value in ("completed", "blocked"):  # 已结束则不重复训练

            return job

        dataset = await self._dataset_repo.get_dataset(job.dataset_id, tenant_id=tenant_id)  # 加载数据集

        if dataset is None:

            raise ValueError(f"数据集不存在: {job.dataset_id}")

        job = await self._trainer.submit(job, dataset)  # 提交训练

        await self._job_repo.save_job(job)  # 持久化

        return job





# 查询微调任务用例

class GetJobUseCase:

    """查询 LoRA 微调任务详情与 A/B 对比."""





    def __init__(self, repo: JobRepository) -> None:

        self._repo = repo  # 注入仓储





    async def execute(self, job_id: str, tenant_id: str | None = None) -> FinetuneJob:

        job = await self._repo.get_job(job_id, tenant_id=tenant_id)  # 加载任务

        if job is None:

            raise ValueError(f"任务不存在: {job_id}")

        return job  # 返回实体
