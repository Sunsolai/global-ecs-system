"""知识平台上下文 - SQL 仓储."""



from sqlalchemy import select  # 导入查询



from app.contexts.knowledge.domain.asset import AssetModality, AssetReviewStatus, KnowledgeAsset  # 导入实体

from app.contexts.knowledge.infrastructure.persistence.models import KnowledgeAssetModel  # 导入 ORM

from app.infra.persistence.codec import parse_iso, to_iso  # 导入时间转换

from app.infra.persistence.engine import Database  # 导入数据库门面

from app.infra.persistence.uow import transactional_session  # 导入事务会话





# 知识资产仓储

class SqlKnowledgeAssetRepository:

    """按租户持久化知识资产."""



    def __init__(self, db: Database) -> None:

        self._db = db  # 数据库门面



    async def save(self, asset: KnowledgeAsset) -> None:

        async with transactional_session(self._db) as session:  # 事务会话

            await session.merge(KnowledgeAssetModel(

                tenant_id=asset.tenant_id,

                id=asset.id,

                title=asset.title,

                modality=asset.modality.value,

                content_uri=asset.content_uri,

                metadata_json=dict(asset.metadata or {}),

                version=asset.version,

                review_status=asset.review_status.value,

                vector_id=asset.vector_id,

                created_at=parse_iso(asset.created_at),

                updated_at=parse_iso(asset.updated_at),

            ))  # upsert



    async def get_by_id(self, asset_id: str, tenant_id: str | None = None) -> KnowledgeAsset | None:

        if not tenant_id:  # SQL 模式必须带租户

            return None

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(KnowledgeAssetModel, {"tenant_id": tenant_id, "id": asset_id})  # 主键

        return self._to_entity(row) if row else None



    async def list_all(self, modality: str | None = None, tenant_id: str | None = None) -> list[KnowledgeAsset]:

        if not tenant_id:  # 未指定租户时不扫描全表

            return []

        async with transactional_session(self._db) as session:  # 事务会话

            stmt = select(KnowledgeAssetModel).where(KnowledgeAssetModel.tenant_id == tenant_id)  # 租户过滤

            if modality:

                stmt = stmt.where(KnowledgeAssetModel.modality == modality)  # 模态过滤

            rows = (await session.execute(stmt)).scalars().all()  # 执行

        return [self._to_entity(row) for row in rows]



    def _to_entity(self, row: KnowledgeAssetModel) -> KnowledgeAsset:

        return KnowledgeAsset(

            id=row.id,

            title=row.title,

            modality=AssetModality(row.modality),

            content_uri=row.content_uri,

            metadata=dict(row.metadata_json or {}),

            version=row.version,

            review_status=AssetReviewStatus(row.review_status),

            vector_id=row.vector_id,

            tenant_id=row.tenant_id,

            created_at=to_iso(row.created_at),

            updated_at=to_iso(row.updated_at),

        )
