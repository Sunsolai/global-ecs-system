"""模型微调上下文 - SQL 仓储."""



from sqlalchemy import select  # 导入查询



from app.contexts.finetune.domain.job import DatasetFormat, FinetuneDataset, FinetuneJob, JobStatus  # 导入实体

from app.contexts.finetune.infrastructure.persistence.models import FinetuneDatasetModel, FinetuneJobModel  # 导入 ORM

from app.infra.persistence.engine import Database  # 导入数据库门面

from app.infra.persistence.uow import transactional_session  # 导入事务会话





# 数据集仓储

class SqlDatasetRepository:

    """按租户保存数据集元数据."""



    def __init__(self, db: Database) -> None:

        self._db = db  # 数据库门面



    async def save_dataset(self, dataset: FinetuneDataset) -> None:

        async with transactional_session(self._db) as session:  # 事务会话

            await session.merge(FinetuneDatasetModel(

                tenant_id=dataset.tenant_id,

                id=dataset.id,

                name=dataset.name,

                format=dataset.format.value,

                record_count=dataset.record_count,

                source_query=dataset.source_query,

                file_path=dataset.file_path,

            ))  # upsert



    async def get_dataset(self, dataset_id: str, tenant_id: str | None = None) -> FinetuneDataset | None:

        if not tenant_id:

            return None

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(FinetuneDatasetModel, {"tenant_id": tenant_id, "id": dataset_id})  # 主键

        return self._to_dataset(row) if row else None



    async def list_datasets(self, tenant_id: str) -> list[FinetuneDataset]:

        async with transactional_session(self._db) as session:  # 事务会话

            rows = (await session.execute(

                select(FinetuneDatasetModel).where(FinetuneDatasetModel.tenant_id == tenant_id)

            )).scalars().all()  # 本租户数据集

        return [self._to_dataset(row) for row in rows]



    def _to_dataset(self, row: FinetuneDatasetModel) -> FinetuneDataset:

        return FinetuneDataset(

            id=row.id,

            name=row.name,

            format=DatasetFormat(row.format),

            record_count=row.record_count,

            source_query=row.source_query,

            file_path=row.file_path,

            tenant_id=row.tenant_id,

        )





# 微调任务仓储

class SqlFinetuneJobRepository:

    """按租户保存 LoRA 任务."""



    def __init__(self, db: Database) -> None:

        self._db = db  # 数据库门面



    async def save_job(self, job: FinetuneJob) -> None:

        async with transactional_session(self._db) as session:  # 事务会话

            await session.merge(FinetuneJobModel(

                tenant_id=job.tenant_id,

                id=job.id,

                dataset_id=job.dataset_id,

                base_model=job.base_model,

                lora_rank=job.lora_rank,

                status=job.status.value,

                metrics=dict(job.metrics or {}),

                ab_compare=dict(job.ab_compare) if job.ab_compare else None,

                completed_at=job.completed_at,

            ))  # upsert



    async def get_job(self, job_id: str, tenant_id: str | None = None) -> FinetuneJob | None:

        if not tenant_id:

            return None

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(FinetuneJobModel, {"tenant_id": tenant_id, "id": job_id})  # 主键

        return self._to_job(row) if row else None



    async def list_jobs(self, tenant_id: str) -> list[FinetuneJob]:

        async with transactional_session(self._db) as session:  # 事务会话

            rows = (await session.execute(

                select(FinetuneJobModel).where(FinetuneJobModel.tenant_id == tenant_id)

            )).scalars().all()  # 本租户任务

        return [self._to_job(row) for row in rows]



    def _to_job(self, row: FinetuneJobModel) -> FinetuneJob:

        return FinetuneJob(

            id=row.id,

            dataset_id=row.dataset_id,

            base_model=row.base_model,

            lora_rank=row.lora_rank,

            status=JobStatus(row.status),

            metrics=dict(row.metrics or {}),

            ab_compare=dict(row.ab_compare) if row.ab_compare else None,

            tenant_id=row.tenant_id,

            completed_at=row.completed_at,

        )
