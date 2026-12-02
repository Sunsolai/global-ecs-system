"""SDD 效能提升上下文 - 表现层路由."""



from fastapi import APIRouter, Depends, HTTPException  # 导入路由与异常

from fastapi.responses import JSONResponse  # 导入 JSON 响应

from pydantic import BaseModel  # 导入请求模型



from app.composition import Container, get_container  # 导入依赖容器

from app.config import settings  # 导入配置

from app.contexts.sdd.application.usecases import GetRunUseCase, StartRunUseCase  # 导入用例

from app.contexts.sdd.infrastructure.factory import build_pipeline_runner  # 导入工厂

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.dependencies import get_auth_context  # 导入鉴权





router = APIRouter(prefix="/sdd", tags=["sdd"])  # SDD 路由器





# 启动运行请求体

class StartRunRequest(BaseModel):

    spec_text: str  # 规格文本

    async_run: bool = False  # 为真时只入队





def _run_body(run) -> dict:

    return {

        "run_id": run.id,

        "spec_text": run.spec_text,

        "status": run.status.value,

        "current_stage": run.current_stage.value if run.current_stage else None,

        "stage_results": [

            {

                "stage": item.stage.value,

                "status": item.status,

                "output": item.output,

                "duration_ms": item.duration_ms,

            }

            for item in run.stage_results

        ],

        "created_at": run.created_at,

        "completed_at": run.completed_at,

    }





# 启动 SDD 流水线

@router.post("/runs")

async def start_run(

    req: StartRunRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    runner = build_pipeline_runner(container.llm, container.metrics)  # mock/live

    usecase = StartRunUseCase(container.bundle.sdd, runner)  # 用例

    if req.async_run:  # 保存 pending 运行后入队

        run = await usecase.execute(req.spec_text, tenant_id=auth_ctx.tenant_id, defer=True)

        job = await container.bundle.jobs.enqueue(

            tenant_id=auth_ctx.tenant_id,

            topic="sdd.run",

            payload={"run_id": run.id},

            resource_id=run.id,

            event_bus=container.event_bus,

        )

        return JSONResponse(status_code=202, content={"job_id": job.id, "status": job.status, "run_id": run.id})

    run = await usecase.execute(req.spec_text, tenant_id=auth_ctx.tenant_id)  # 同步执行

    return {

        "run_id": run.id,

        "status": run.status.value,

        "stages_completed": len(run.stage_results),

        "current_stage": run.current_stage.value if run.current_stage else None,

        "mode": getattr(runner, "mode", settings.resolved_llm_mode()),

    }





# 运行列表

@router.get("/runs")

async def list_runs(

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    runs = await container.bundle.sdd.list_runs(auth_ctx.tenant_id)  # 本租户运行

    return {"runs": [_run_body(item) for item in runs]}





# 查询 SDD 运行详情

@router.get("/runs/{run_id}")

async def get_run(

    run_id: str,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    usecase = GetRunUseCase(container.bundle.sdd)  # 用例

    try:

        run = await usecase.execute(run_id, tenant_id=auth_ctx.tenant_id)

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return _run_body(run)
