"""SDD 上下文 - SQL 仓储."""



from sqlalchemy import select  # 导入查询



from app.contexts.sdd.domain.run import PipelineStage, RunStatus, SddRun, StageResult  # 导入实体

from app.contexts.sdd.infrastructure.persistence.models import SddRunModel  # 导入 ORM

from app.infra.persistence.engine import Database  # 导入数据库门面

from app.infra.persistence.uow import transactional_session  # 导入事务会话





# SDD 运行仓储

class SqlSddRunRepository:

    """按租户保存流水线运行."""



    def __init__(self, db: Database) -> None:

        self._db = db  # 数据库门面



    async def save(self, run: SddRun) -> None:

        async with transactional_session(self._db) as session:  # 事务会话

            await session.merge(SddRunModel(

                tenant_id=run.tenant_id,

                id=run.id,

                spec_text=run.spec_text,

                status=run.status.value,

                current_stage=run.current_stage.value if run.current_stage else None,

                stage_results=[

                    {

                        "stage": item.stage.value,

                        "status": item.status,

                        "output": item.output,

                        "duration_ms": item.duration_ms,

                    }

                    for item in run.stage_results

                ],

                completed_at=run.completed_at,

            ))  # upsert



    async def get_by_id(self, run_id: str, tenant_id: str | None = None) -> SddRun | None:

        if not tenant_id:

            return None

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(SddRunModel, {"tenant_id": tenant_id, "id": run_id})  # 主键

        return self._to_entity(row) if row else None



    async def list_runs(self, tenant_id: str) -> list[SddRun]:

        async with transactional_session(self._db) as session:  # 事务会话

            rows = (await session.execute(

                select(SddRunModel).where(SddRunModel.tenant_id == tenant_id)

            )).scalars().all()  # 本租户运行

        return [self._to_entity(row) for row in rows]



    def _to_entity(self, row: SddRunModel) -> SddRun:

        run = SddRun(

            id=row.id,

            spec_text=row.spec_text,

            tenant_id=row.tenant_id,

            status=RunStatus(row.status),

            completed_at=row.completed_at,

        )

        if row.current_stage:  # 当前阶段

            run.current_stage = PipelineStage(row.current_stage)

        for item in row.stage_results or []:  # 阶段结果

            run.stage_results.append(StageResult(

                stage=PipelineStage(item["stage"]),

                status=item["status"],

                output=item.get("output") or {},

                duration_ms=item.get("duration_ms", 0),

            ))

        return run
