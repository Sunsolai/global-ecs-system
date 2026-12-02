"""员工考核上下文 - SQL 仓储."""



from dataclasses import asdict  # 导入 dataclass 转字典

from sqlalchemy import select  # 导入查询



from app.contexts.assessment.domain.session import (  # 导入实体

    AssessmentSession,

    CapabilityReport,

    DialogueTurn,

    RubricScore,

    SessionStatus,

)

from app.contexts.assessment.infrastructure.persistence.models import AssessmentSessionModel  # 导入 ORM

from app.infra.persistence.engine import Database  # 导入数据库门面

from app.infra.persistence.uow import transactional_session  # 导入事务会话





# 考核会话仓储

class SqlAssessmentSessionRepository:

    """按租户保存考核会话."""



    def __init__(self, db: Database) -> None:

        self._db = db  # 数据库门面



    async def save(self, session_entity: AssessmentSession) -> None:

        report = None  # 报告 JSON

        if session_entity.report:

            report = {

                "session_id": session_entity.report.session_id,

                "overall_score": session_entity.report.overall_score,

                "rubric_scores": [asdict(item) for item in session_entity.report.rubric_scores],

                "strengths": list(session_entity.report.strengths),

                "improvements": list(session_entity.report.improvements),

                "generated_at": session_entity.report.generated_at,

            }

        async with transactional_session(self._db) as session:  # 事务会话

            await session.merge(AssessmentSessionModel(

                tenant_id=session_entity.tenant_id,

                id=session_entity.id,

                trainee_id=session_entity.trainee_id,

                scenario=session_entity.scenario,

                status=session_entity.status.value,

                dialogue=[asdict(turn) for turn in session_entity.dialogue],

                report=report,

            ))  # upsert



    async def get_by_id(self, session_id: str, tenant_id: str | None = None) -> AssessmentSession | None:

        if not tenant_id:

            return None

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(AssessmentSessionModel, {"tenant_id": tenant_id, "id": session_id})  # 主键

        return self._to_entity(row) if row else None



    async def list_sessions(self, tenant_id: str) -> list[AssessmentSession]:

        async with transactional_session(self._db) as session:  # 事务会话

            rows = (await session.execute(

                select(AssessmentSessionModel).where(AssessmentSessionModel.tenant_id == tenant_id)

            )).scalars().all()  # 本租户会话

        return [self._to_entity(row) for row in rows]



    def _to_entity(self, row: AssessmentSessionModel) -> AssessmentSession:

        entity = AssessmentSession(

            id=row.id,

            trainee_id=row.trainee_id,

            scenario=row.scenario,

            status=SessionStatus(row.status),

            dialogue=[DialogueTurn(**item) for item in (row.dialogue or [])],

            tenant_id=row.tenant_id,

        )

        if row.report:  # 重建报告

            raw = row.report

            entity.report = CapabilityReport(

                session_id=raw["session_id"],

                overall_score=raw["overall_score"],

                rubric_scores=[RubricScore(**item) for item in raw.get("rubric_scores", [])],

                strengths=list(raw.get("strengths") or []),

                improvements=list(raw.get("improvements") or []),

                generated_at=raw.get("generated_at", ""),

            )

        return entity
