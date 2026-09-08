"""员工考核上下文 - 表现层路由."""





from fastapi import APIRouter, Depends, HTTPException  # 导入路由与异常

from pydantic import BaseModel, Field  # 导入请求模型



from app.composition import Container, get_container  # 导入依赖容器

from app.config import settings  # 导入配置

from app.contexts.assessment.application.usecases import (  # 导入用例

    CreateSessionUseCase,

    GetReportUseCase,

    SimulateDialogueUseCase,

)

from app.contexts.assessment.infrastructure.factory import build_customer_simulator, build_report_generator  # 导入工厂

from app.contexts.assessment.infrastructure.file_store import JsonSessionRepository  # 导入仓储





router = APIRouter(prefix="/assessment", tags=["assessment"])  # 员工考核路由器

_repo = JsonSessionRepository()  # 会话仓储（文件持久化）





# 创建会话请求体

class CreateSessionRequest(BaseModel):

    trainee_id: str  # 被考核员工 ID

    scenario: str = Field(default="跨境电商商品咨询场景")  # 考核场景





# 模拟对话请求体

class SimulateRequest(BaseModel):

    trainee_response: str  # 学员本轮回复





# 创建考核会话

@router.post("/sessions")

async def create_session(req: CreateSessionRequest):

    usecase = CreateSessionUseCase(_repo)

    session = await usecase.execute(trainee_id=req.trainee_id, scenario=req.scenario)

    return {

        "session_id": session.id,

        "trainee_id": session.trainee_id,

        "scenario": session.scenario,

        "status": session.status.value,

    }





# 模拟客户对话

@router.post("/sessions/{session_id}/simulate")

async def simulate_dialogue(session_id: str, req: SimulateRequest, container: Container = Depends(get_container)):

    simulator = build_customer_simulator(container.llm, container.metrics)

    report_gen = build_report_generator(container.llm, container.metrics)

    usecase = SimulateDialogueUseCase(_repo, simulator, report_gen)

    try:

        result = await usecase.execute(session_id, req.trainee_response)

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    result["mode"] = getattr(simulator, "mode", settings.resolved_llm_mode())

    return result





# 获取能力报告

@router.get("/sessions/{session_id}/report")

async def get_report(session_id: str, container: Container = Depends(get_container)):

    report_gen = build_report_generator(container.llm, container.metrics)

    usecase = GetReportUseCase(_repo, report_gen)

    try:

        report = await usecase.execute(session_id)

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if isinstance(report, dict):

        report["mode"] = getattr(report_gen, "mode", settings.resolved_llm_mode())

    return report
