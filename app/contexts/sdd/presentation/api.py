"""SDD 效能提升上下文 - 表现层路由."""





from fastapi import APIRouter, Depends, HTTPException  # 导入路由与异常

from pydantic import BaseModel  # 导入请求模型



from app.composition import Container, get_container  # 导入依赖容器

from app.config import settings  # 导入配置

from app.contexts.sdd.application.usecases import GetRunUseCase, StartRunUseCase  # 导入用例

from app.contexts.sdd.infrastructure.factory import build_pipeline_runner  # 导入工厂

from app.contexts.sdd.infrastructure.pipeline_runner import JsonSddRunRepository  # 导入仓储





router = APIRouter(prefix="/sdd", tags=["sdd"])  # SDD 路由器

_repo = JsonSddRunRepository()  # 运行仓储





# 启动运行请求体

class StartRunRequest(BaseModel):

    spec_text: str  # 规格文本





# 启动 SDD 流水线

@router.post("/runs")

async def start_run(req: StartRunRequest, container: Container = Depends(get_container)):

    runner = build_pipeline_runner(container.llm, container.metrics)

    usecase = StartRunUseCase(_repo, runner)

    run = await usecase.execute(req.spec_text)

    return {

        "run_id": run.id,

        "status": run.status.value,

        "stages_completed": len(run.stage_results),

        "current_stage": run.current_stage.value if run.current_stage else None,

        "mode": getattr(runner, "mode", settings.resolved_llm_mode()),

    }





# 查询 SDD 运行详情

@router.get("/runs/{run_id}")

async def get_run(run_id: str):

    usecase = GetRunUseCase(_repo)

    try:

        run = await usecase.execute(run_id)

    except ValueError as exc:

        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return {

        "run_id": run.id,

        "spec_text": run.spec_text,

        "status": run.status.value,

        "current_stage": run.current_stage.value if run.current_stage else None,

        "stage_results": [

            {

                "stage": sr.stage.value,

                "status": sr.status,

                "output": sr.output,

                "duration_ms": sr.duration_ms,

            }

            for sr in run.stage_results

        ],

        "created_at": run.created_at,

        "completed_at": run.completed_at,

    }
