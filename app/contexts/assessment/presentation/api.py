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

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.dependencies import get_auth_context  # 导入鉴权





router = APIRouter(prefix="/assessment", tags=["assessment"])  # 员工考核路由器





# 创建会话请求体

class CreateSessionRequest(BaseModel):

    trainee_id: str  # 被考核员工 ID

    scenario: str = Field(default="跨境电商商品咨询场景")  # 考核场景





# 模拟对话请求体

class SimulateRequest(BaseModel):

    trainee_response: str  # 学员本轮回复





# 创建考核会话

@router.post("/sessions")

async def create_session(

    req: CreateSessionRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    usecase = CreateSessionUseCase(container.bundle.assessment)  # 用例

    session = await usecase.execute(

        trainee_id=req.trainee_id,

        scenario=req.scenario,

        tenant_id=auth_ctx.tenant_id,

    )

    return {

        "session_id": session.id,

        "trainee_id": session.trainee_id,

        "scenario": session.scenario,

        "status": session.status.value,

    }





# 会话列表

@router.get("/sessions")

async def list_sessions(

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    sessions = await container.bundle.assessment.list_sessions(auth_ctx.tenant_id)  # 本租户会话

    return {

        "sessions": [

            {

                "session_id": item.id,

                "trainee_id": item.trainee_id,

                "scenario": item.scenario,

                "status": item.status.value,

                "turn_count": len(item.dialogue),

            }

            for item in sessions

        ]

    }





# 模拟客户对话

@router.post("/sessions/{session_id}/simulate")

async def simulate_dialogue(

    session_id: str,

    req: SimulateRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    simulator = build_customer_simulator(container.llm, container.metrics)  # mock/live

    report_gen = build_report_generator(container.llm, container.metrics)  # mock/live

    usecase = SimulateDialogueUseCase(container.bundle.assessment, simulator, report_gen)  # 用例

    try:

        result = await usecase.execute(session_id, req.trainee_response, tenant_id=auth_ctx.tenant_id)

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    result["mode"] = getattr(simulator, "mode", settings.resolved_llm_mode())

    return result





# 获取能力报告

@router.get("/sessions/{session_id}/report")

async def get_report(

    session_id: str,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    report_gen = build_report_generator(container.llm, container.metrics)  # mock/live

    usecase = GetReportUseCase(container.bundle.assessment, report_gen)  # 用例

    try:

        report = await usecase.execute(session_id, tenant_id=auth_ctx.tenant_id)

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if isinstance(report, dict):

        report["mode"] = getattr(report_gen, "mode", settings.resolved_llm_mode())

    return report
