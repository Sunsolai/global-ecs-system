"""数据中台上下文 - SQL 仓储."""



from sqlalchemy import delete, select  # 导入删除与查询



from app.contexts.dataplatform.domain.data_layer import DataLayer  # 导入数据层

from app.contexts.dataplatform.domain.data_record import DataRecord  # 导入记录实体

from app.contexts.dataplatform.domain.data_source import DataSource  # 导入数据源实体

from app.contexts.dataplatform.domain.quality_score import QualityScore  # 导入质量分

from app.contexts.dataplatform.infrastructure.persistence.models import DataRecordModel, DataSourceModel  # 导入 ORM

from app.infra.persistence.codec import to_iso  # 导入时间序列化

from app.infra.persistence.engine import Database  # 导入数据库门面

from app.infra.persistence.uow import transactional_session  # 导入事务会话





# 数据源仓储

class SqlDataSourceRepository:

    """按租户读写数据源."""



    def __init__(self, db: Database) -> None:

        self._db = db  # 数据库门面



    async def list_sources(self, tenant_id: str) -> list[DataSource]:

        async with transactional_session(self._db) as session:  # 事务会话

            rows = (await session.execute(

                select(DataSourceModel).where(DataSourceModel.tenant_id == tenant_id)

            )).scalars().all()  # 查询本租户

        return [

            DataSource(

                id=row.id,

                name=row.name,

                source_type=row.source_type,

                tenant_id=row.tenant_id,

                config=dict(row.config or {}),

                enabled=bool(row.enabled),

            )

            for row in rows

        ]



    async def save_source(self, source: DataSource) -> None:

        async with transactional_session(self._db) as session:  # 事务会话

            await session.merge(DataSourceModel(

                tenant_id=source.tenant_id,

                id=source.id,

                name=source.name,

                source_type=source.source_type,

                config=dict(source.config or {}),

                enabled=source.enabled,

            ))  # upsert



    async def get_source(self, tenant_id: str, source_id: str) -> DataSource | None:

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(DataSourceModel, {"tenant_id": tenant_id, "id": source_id})  # 主键

        if row is None:

            return None

        return DataSource(

            id=row.id,

            name=row.name,

            source_type=row.source_type,

            tenant_id=row.tenant_id,

            config=dict(row.config or {}),

            enabled=bool(row.enabled),

        )





# 分层记录仓储

class SqlDataRecordRepository:

    """按租户与数据层读写记录."""



    def __init__(self, db: Database) -> None:

        self._db = db  # 数据库门面



    async def append_records(self, tenant_id: str, layer: DataLayer, records: list[DataRecord]) -> None:

        async with transactional_session(self._db) as session:  # 同一事务写入一批

            for record in records:

                await session.merge(self._to_model(tenant_id, layer, record))  # upsert



    async def list_records(self, tenant_id: str, layer: DataLayer) -> list[DataRecord]:

        async with transactional_session(self._db) as session:  # 事务会话

            rows = (await session.execute(

                select(DataRecordModel).where(

                    DataRecordModel.tenant_id == tenant_id,

                    DataRecordModel.layer == layer.value,

                )

            )).scalars().all()  # 本层记录

        return [self._to_entity(row) for row in rows]



    async def clear_layer(self, tenant_id: str, layer: DataLayer) -> None:

        async with transactional_session(self._db) as session:  # 事务会话

            await session.execute(

                delete(DataRecordModel).where(

                    DataRecordModel.tenant_id == tenant_id,

                    DataRecordModel.layer == layer.value,

                )

            )  # 清空该层



    def _to_model(self, tenant_id: str, layer: DataLayer, record: DataRecord) -> DataRecordModel:

        return DataRecordModel(

            tenant_id=tenant_id,

            id=record.id,

            source_id=record.source_id,

            layer=layer.value,

            record_type=record.record_type,

            payload=dict(record.payload or {}),

            quality=record.quality.to_dict() if record.quality else None,

            parent_id=record.parent_id,

        )



    def _to_entity(self, row: DataRecordModel) -> DataRecord:

        quality = QualityScore.from_dict(row.quality) if row.quality else None  # 反序列化质量分

        return DataRecord(

            id=row.id,

            source_id=row.source_id,

            layer=DataLayer(row.layer),

            tenant_id=row.tenant_id,

            payload=dict(row.payload or {}),

            record_type=row.record_type,

            quality=quality,

            parent_id=row.parent_id,

            created_at=to_iso(row.created_at),

        )
