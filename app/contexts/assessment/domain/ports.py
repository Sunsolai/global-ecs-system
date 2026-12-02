"""员工考核上下文 - 领域出站端口."""





from typing import Protocol, runtime_checkable  # 导入协议类型与运行时检查装饰器



from app.contexts.assessment.domain.session import AssessmentSession, CapabilityReport, DialogueTurn  # 导入实体





# 考核会话仓储端口

@runtime_checkable

class AssessmentSessionRepository(Protocol):

    """考核会话持久化端口."""





    async def save(self, session: AssessmentSession) -> None: ...





    async def get_by_id(self, session_id: str, tenant_id: str | None = None) -> AssessmentSession | None: ...



    async def list_sessions(self, tenant_id: str) -> list[AssessmentSession]: ...





# 客户对话模拟端口

@runtime_checkable

class CustomerSimulatorPort(Protocol):

    """AI 扮客户模拟对话端口."""





    async def simulate_turn(

        self,

        *,

        scenario: str,

        dialogue_history: list[DialogueTurn],

        trainee_response: str,

    ) -> DialogueTurn: ...





# 能力报告生成端口

@runtime_checkable

class ReportGeneratorPort(Protocol):

    """Rubric 评分与能力报告生成端口."""





    async def generate_report(self, session: AssessmentSession) -> CapabilityReport: ...
