"""员工考核上下文 - 应用用例."""





import uuid  # 导入 UUID 生成



from app.contexts.assessment.domain.session import AssessmentSession  # 导入领域实体

from app.contexts.assessment.domain.ports import (  # 导入端口

    AssessmentSessionRepository,

    CustomerSimulatorPort,

    ReportGeneratorPort,

)





# 创建考核会话用例

class CreateSessionUseCase:

    """创建新的销售对话考核会话."""





    def __init__(self, repo: AssessmentSessionRepository) -> None:

        self._repo = repo  # 注入仓储





    async def execute(self, *, trainee_id: str, scenario: str, tenant_id: str = "default") -> AssessmentSession:

        session = AssessmentSession(  # 构造会话

            id=str(uuid.uuid4()),

            trainee_id=trainee_id,

            scenario=scenario,

            tenant_id=tenant_id,

        )

        await self._repo.save(session)  # 持久化

        return session  # 返回实体





# 模拟客户对话用例

class SimulateDialogueUseCase:

    """追加学员回复并获取 AI 客户下一轮."""





    def __init__(

        self,

        repo: AssessmentSessionRepository,

        simulator: CustomerSimulatorPort,

        report_gen: ReportGeneratorPort,

    ) -> None:

        self._repo = repo  # 注入仓储

        self._simulator = simulator  # 注入模拟器

        self._report_gen = report_gen  # 注入报告生成器





    async def execute(self, session_id: str, trainee_response: str, tenant_id: str = "default") -> dict:

        session = await self._repo.get_by_id(session_id, tenant_id=tenant_id)  # 加载会话

        if session is None:

            raise ValueError(f"会话不存在: {session_id}")

        session.add_turn("trainee", trainee_response)  # 记录学员回复

        customer_turn = await self._simulator.simulate_turn(  # AI 客户回复

            scenario=session.scenario,

            dialogue_history=session.dialogue,

            trainee_response=trainee_response,

        )

        session.add_turn(customer_turn.role, customer_turn.content)  # 记录客户回复

        if len(session.dialogue) >= 6:  # 达到轮次上限则生成报告

            report = await self._report_gen.generate_report(session)  # 生成能力报告

            session.complete(report)  # 标记完成

        await self._repo.save(session)  # 持久化

        return {  # 返回本轮结果

            "session_id": session.id,

            "status": session.status.value,

            "customer_reply": customer_turn.content,

            "turn_count": len(session.dialogue),

        }





# 获取能力报告用例

class GetReportUseCase:

    """获取考核会话的能力报告."""





    def __init__(self, repo: AssessmentSessionRepository, report_gen: ReportGeneratorPort) -> None:

        self._repo = repo  # 注入仓储

        self._report_gen = report_gen  # 注入报告生成器





    async def execute(self, session_id: str, tenant_id: str = "default") -> dict:

        session = await self._repo.get_by_id(session_id, tenant_id=tenant_id)  # 加载会话

        if session is None:

            raise ValueError(f"会话不存在: {session_id}")

        if session.report is None:  # 尚未生成报告

            report = await self._report_gen.generate_report(session)  # 即时生成

            session.complete(report)  # 绑定报告

            await self._repo.save(session)  # 持久化

        report = session.report  # 取报告

        return {  # 返回报告 JSON

            "session_id": report.session_id,

            "overall_score": report.overall_score,

            "rubric_scores": [

                {"dimension": r.dimension, "score": r.score, "max_score": r.max_score, "feedback": r.feedback}

                for r in report.rubric_scores

            ],

            "strengths": report.strengths,

            "improvements": report.improvements,

            "generated_at": report.generated_at,

        }
