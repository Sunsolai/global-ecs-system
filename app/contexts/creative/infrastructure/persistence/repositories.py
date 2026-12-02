"""素材生成上下文 - SQL 仓储."""



from sqlalchemy import select  # 导入查询



from app.contexts.creative.domain.copy import ComplianceResult, CopyTemplate, CopyVariant, GeneratedCopy  # 导入实体

from app.contexts.creative.infrastructure.persistence.models import GeneratedCopyModel  # 导入 ORM

from app.infra.persistence.codec import to_iso  # 导入时间序列化

from app.infra.persistence.engine import Database  # 导入数据库门面

from app.infra.persistence.uow import transactional_session  # 导入事务会话





# 文案仓储

class SqlCopyRepository:

    """按租户保存文案生成历史."""



    def __init__(self, db: Database) -> None:

        self._db = db  # 数据库门面



    async def save(self, copy: GeneratedCopy) -> None:

        async with transactional_session(self._db) as session:  # 事务会话

            await session.merge(GeneratedCopyModel(

                tenant_id=copy.tenant_id,

                id=copy.request_id,

                product_name=copy.product_name,

                template=copy.template,

                brand_tone=copy.brand_tone,

                keywords=list(copy.keywords or []),

                variants=[

                    {"variant_id": item.variant_id, "text": item.text, "template": item.template.value}

                    for item in copy.variants

                ],

                compliance=self._compliance_dict(copy.compliance),

            ))  # upsert



    async def get(self, request_id: str, tenant_id: str | None = None) -> GeneratedCopy | None:

        if not tenant_id:

            return None

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(GeneratedCopyModel, {"tenant_id": tenant_id, "id": request_id})  # 主键

        return self._to_entity(row) if row else None



    async def list_copies(self, tenant_id: str) -> list[GeneratedCopy]:

        async with transactional_session(self._db) as session:  # 事务会话

            rows = (await session.execute(

                select(GeneratedCopyModel).where(GeneratedCopyModel.tenant_id == tenant_id)

            )).scalars().all()  # 本租户历史

        return [self._to_entity(row) for row in rows]



    def _compliance_dict(self, result: ComplianceResult | None) -> dict | None:

        if result is None:

            return None

        return {"passed": result.passed, "violations": list(result.violations), "suggestions": list(result.suggestions)}



    def _to_entity(self, row: GeneratedCopyModel) -> GeneratedCopy:

        compliance = None  # 默认可无合规结果

        if row.compliance:

            compliance = ComplianceResult(

                passed=bool(row.compliance.get("passed")),

                violations=list(row.compliance.get("violations") or []),

                suggestions=list(row.compliance.get("suggestions") or []),

            )

        variants = [

            CopyVariant(

                variant_id=item.get("variant_id", ""),

                text=item.get("text", ""),

                template=CopyTemplate(item.get("template", row.template)),

            )

            for item in (row.variants or [])

        ]

        return GeneratedCopy(

            request_id=row.id,

            product_name=row.product_name,

            tenant_id=row.tenant_id,

            template=row.template,

            brand_tone=row.brand_tone,

            keywords=list(row.keywords or []),

            variants=variants,

            compliance=compliance,

            created_at=to_iso(row.created_at),

        )
