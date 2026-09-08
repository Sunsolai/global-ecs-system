"""AI Infra 统一控制台 - Agent 注册 / 配额 / 脚手架 / P3 健康度."""





from fastapi import APIRouter, Depends  # 导入路由与依赖

from pydantic import BaseModel, Field  # 导入请求模型



from app.composition import Container, get_container  # 导入依赖容器

from app.config import settings  # 导入全局配置

from app.infra.harness.baseline import BaselineStore  # 导入基线存储

from app.infra.harness.reporter import EvalReporter  # 导入报告器

from app.infra.llm.context_bridge import parse_llm_usage_ratio  # 导入 mock/live 比例解析





router = APIRouter(prefix="/console", tags=["console"])  # 统一控制台路由器





# 十项目上下文元数据（P3 LLM 接入状态）

CONTEXT_META = [

    {"name": "advisory", "prefix": "/chat", "llm_wired": True, "live_features": ["agent", "chat"]},

    {"name": "dataplatform", "prefix": "/dataplatform", "llm_wired": False, "live_features": ["synthesize"]},

    {"name": "knowledge", "prefix": "/knowledge", "llm_wired": False, "live_features": ["index"]},

    {"name": "creative", "prefix": "/creative", "llm_wired": True, "live_features": ["copy", "compliance"]},

    {"name": "assessment", "prefix": "/assessment", "llm_wired": True, "live_features": ["simulator", "report"]},

    {"name": "videoclip", "prefix": "/videoclip", "llm_wired": True, "live_features": ["asr", "highlights", "ffmpeg"]},

    {"name": "finetune", "prefix": "/finetune", "llm_wired": False, "live_features": ["dataset", "lora"]},

    {"name": "sdd", "prefix": "/sdd", "llm_wired": True, "live_features": ["pipeline"]},

]





# 脚手架生成请求

class ScaffoldRequest(BaseModel):

    context_name: str = Field(description="新限界上下文名称，如 logistics")

    agent_name: str = Field(description="Agent 名称")

    description: str = Field(default="", description="Agent 说明")





# 控制台总览：健康度 + mock/live 比例 + 成本分摊

@router.get("/overview")

async def overview(container: Container = Depends(get_container)):

    metrics = container.metrics.snapshot()  # 指标快照

    governance = await container.governance.snapshot()  # 治理快照

    db_ok = await container.db.ping()  # 数据库探活

    llm_ratio = parse_llm_usage_ratio(metrics)  # 各上下文 mock/live 比

    cost = metrics.get("cost", {})  # 成本快照

    latest_report = EvalReporter().load_latest()  # 最新评测报告

    eval_summary: dict | None = None

    if latest_report is not None:

        regression = BaselineStore().compare(latest_report)

        eval_summary = {

            "suite_mode": latest_report.get("suite_mode", settings.eval_suite),

            "latest_run_id": latest_report.get("run_id"),

            "pass_rate": latest_report.get("pass_rate"),

            "total": latest_report.get("total"),

            "passed": latest_report.get("passed"),

            "failed": latest_report.get("failed"),

            "duration_ms": latest_report.get("duration_ms"),

            "by_context": latest_report.get("by_context"),

            "regression": regression,

            "metrics": {

                "runs_total": metrics.get("eval.runs.total", 0),

                "cases_total": metrics.get("eval.cases.total", 0),

            },

        }

    return {

        "agents": container.agent_registry.snapshot(),

        "event_bus": container.event_bus.backend_mode,

        "governance": governance,

        "cost": cost,

        "cost_by_tenant": cost.get("by_tenant", {}),

        "platform": {

            "llm_mode": container.llm.mode,

            "embedding_mode": settings.resolved_embedding_mode(),

            "asr_mode": settings.resolved_asr_mode(),

            "ffmpeg_mode": settings.resolved_ffmpeg_mode(),

            "eval_judge_mode": settings.resolved_eval_judge_mode(),

            "eval_suite": settings.eval_suite,

            "industry_id": settings.industry_id,

        },

        "health": {

            "status": "ok" if db_ok else "degraded",

            "database": "ok" if db_ok else "unavailable",

            "event_bus": container.event_bus.backend_mode,

        },

        "llm_usage_ratio": llm_ratio,

        "contexts": CONTEXT_META,

        "eval_summary": eval_summary,

    }





# 租户配额与成本分摊视图

@router.get("/quotas")

async def quotas(container: Container = Depends(get_container)):

    snap = await container.governance.snapshot()  # 治理快照

    cost = container.metrics.snapshot().get("cost", {})  # 成本快照

    return {"quota": snap.get("quota", {}), "cost_by_tenant": cost.get("by_tenant", {})}





# 一键派生新 Agent 脚手架（生成目录结构说明）

@router.post("/scaffold")

async def scaffold(req: ScaffoldRequest, container: Container = Depends(get_container)):

    ctx = req.context_name.strip().lower()  # 规范化上下文名

    base = f"app/contexts/{ctx}"  # 目标根路径

    structure = [  # 标准四层骨架

        f"{base}/domain/ports.py",

        f"{base}/domain/__init__.py",

        f"{base}/application/usecases/__init__.py",

        f"{base}/infrastructure/__init__.py",

        f"{base}/presentation/api.py",

    ]

    container.agent_registry.register(  # 预登记到注册表

        req.agent_name,

        description=req.description or f"{ctx} 上下文 Agent",

        context=ctx,

        tags=["scaffold", "pending"],

    )

    return {

        "context": ctx,

        "agent": req.agent_name,

        "suggested_paths": structure,

        "next_steps": [

            "复制 contexts/advisory/ 四层骨架",

            "在 presentation/api.py 定义 APIRouter",

            "在 app/presentation/asgi.py 挂载 router",

        ],

    }
