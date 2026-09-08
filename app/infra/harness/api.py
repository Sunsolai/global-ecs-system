"""Harness 评测底座 - 批量评测 API、异步 Job 与报告输出."""

from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.composition import Container, get_container
from app.config import settings
from app.infra.context import RequestContext
from app.infra.harness.authz import require_eval_permission
from app.infra.harness.baseline import BaselineStore
from app.infra.harness.job_runner import schedule_eval_job
from app.infra.harness.job_store import EvalJobStore, JobSuite
from app.infra.harness.reporter import EvalReporter
from app.infra.harness.runner import EvalRunner, default_cases_path, run_evaluation

router = APIRouter(prefix="/eval", tags=["harness"])


class EvalBatchRequest(BaseModel):
    case_ids: list[str] | None = Field(default=None, description="指定用例 ID，空则全量")
    save_report: bool = Field(default=True, description="是否持久化报告")
    compare_baseline: bool = Field(default=True, description="是否与基线对比")
    suite_mode: str | None = Field(default=None, description="smoke | full | industry，空则用配置默认值")


class BaselineSaveRequest(BaseModel):
    run_id: str | None = Field(default=None, description="以某次 run 为基线，空则用最新报告")
    scope: str = Field(default="global", description="global 或具体 context 名")


class EvalJobCreateRequest(BaseModel):
    suite: JobSuite = Field(default="full", description="smoke | full | industry | advisory")
    save_report: bool = Field(default=True, description="是否持久化报告")
    compare_baseline: bool = Field(default=True, description="是否与基线对比")
    async_run: bool | None = Field(default=None, description="空则遵循 GLOBEX_EVAL_JOB_ASYNC")


def _audit_eval(container: Container, ctx: RequestContext, event_type: str, **details: Any) -> None:
    container.audit.log(event_type, ctx, **details)


def _build_runner(container: Container, cases_path: Path | None = None) -> EvalRunner:
    return EvalRunner(container, cases_path or default_cases_path())


async def _maybe_async_eval(
    container: Container,
    ctx: RequestContext,
    *,
    suite: JobSuite,
    save_report: bool,
    compare_baseline: bool,
    force_sync: bool = False,
) -> dict[str, Any]:
    use_async = settings.eval_job_async and not force_sync
    if not use_async:
        params: dict[str, Any] = {
            "save_report": save_report,
            "compare_baseline": compare_baseline,
            "parallelism": settings.eval_parallelism,
        }
        if suite == "advisory":
            params["suite"] = False
        else:
            params["suite"] = True
            params["suite_mode"] = suite
        report = await run_evaluation(container, **params)
        _audit_eval(container, ctx, "eval.run.sync", suite=suite, run_id=report.get("run_id"))
        return report

    store = EvalJobStore()
    job = store.create(
        suite=suite,
        industry_id=settings.industry_id,
        triggered_by=ctx.user_id,
        tenant_id=ctx.tenant_id,
    )
    schedule_eval_job(
        job.id,
        container,
        suite=suite,
        save_report=save_report,
        compare_baseline=compare_baseline,
    )
    _audit_eval(container, ctx, "eval.job.created", job_id=job.id, suite=suite)
    return {"job_id": job.id, "status": job.status, "suite": job.suite}


@router.post("/run")
async def eval_run(
    container: Container = Depends(get_container),
    ctx: RequestContext = Depends(require_eval_permission()),
):
    return await _maybe_async_eval(
        container,
        ctx,
        suite="full",
        save_report=True,
        compare_baseline=True,
    )


@router.post("/run/advisory")
async def eval_run_advisory(
    container: Container = Depends(get_container),
    ctx: RequestContext = Depends(require_eval_permission()),
):
    return await _maybe_async_eval(
        container,
        ctx,
        suite="advisory",
        save_report=True,
        compare_baseline=True,
        force_sync=True,
    )


@router.post("/run/suite")
async def eval_run_suite(
    container: Container = Depends(get_container),
    ctx: RequestContext = Depends(require_eval_permission()),
):
    return await _maybe_async_eval(
        container,
        ctx,
        suite=settings.eval_suite if settings.eval_suite in ("smoke", "full", "industry") else "full",
        save_report=True,
        compare_baseline=True,
    )


@router.post("/batch")
async def eval_batch(
    req: EvalBatchRequest,
    container: Container = Depends(get_container),
    ctx: RequestContext = Depends(require_eval_permission()),
):
    report = await run_evaluation(
        container,
        case_ids=req.case_ids,
        save_report=req.save_report,
        compare_baseline=req.compare_baseline,
        suite=True,
        suite_mode=req.suite_mode,
        parallelism=settings.eval_parallelism,
    )
    _audit_eval(container, ctx, "eval.batch", run_id=report.get("run_id"), total=report.get("total"))
    return report


@router.post("/jobs")
async def eval_create_job(
    req: EvalJobCreateRequest,
    container: Container = Depends(get_container),
    ctx: RequestContext = Depends(require_eval_permission()),
):
    use_async = req.async_run if req.async_run is not None else settings.eval_job_async
    if not use_async:
        params: dict[str, Any] = {
            "save_report": req.save_report,
            "compare_baseline": req.compare_baseline,
            "parallelism": settings.eval_parallelism,
        }
        if req.suite == "advisory":
            params["suite"] = False
        else:
            params["suite"] = True
            params["suite_mode"] = req.suite
        report = await run_evaluation(container, **params)
        _audit_eval(container, ctx, "eval.job.sync", suite=req.suite, run_id=report.get("run_id"))
        return {"status": "completed", "report": report}

    store = EvalJobStore()
    job = store.create(
        suite=req.suite,
        industry_id=settings.industry_id,
        triggered_by=ctx.user_id,
        tenant_id=ctx.tenant_id,
    )
    schedule_eval_job(
        job.id,
        container,
        suite=req.suite,
        save_report=req.save_report,
        compare_baseline=req.compare_baseline,
    )
    _audit_eval(container, ctx, "eval.job.created", job_id=job.id, suite=req.suite)
    return job.to_dict()


@router.get("/jobs")
async def eval_list_jobs(limit: int = Query(default=20, ge=1, le=100)):
    return {"jobs": EvalJobStore().list_jobs(limit=limit)}


@router.get("/jobs/{job_id}")
async def eval_get_job(job_id: str):
    job = EvalJobStore().load(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail=f"任务不存在: {job_id}")
    payload = job.to_dict()
    if job.run_id:
        report = EvalReporter().load_run(job.run_id)
        if report is not None:
            payload["report"] = report
    return payload


@router.get("/baseline")
async def eval_get_baseline(scope: str = "global"):
    baseline = BaselineStore().load_baseline(scope)
    if baseline is None:
        raise HTTPException(status_code=404, detail="尚无回归基线")
    return baseline


@router.post("/baseline")
async def eval_save_baseline(
    req: BaselineSaveRequest,
    container: Container = Depends(get_container),
    ctx: RequestContext = Depends(require_eval_permission(admin=True)),
):
    reporter = EvalReporter()
    if req.run_id:
        report = reporter.load_run(req.run_id)
    else:
        report = reporter.load_latest()

    if report is None:
        raise HTTPException(status_code=404, detail="找不到可固化为基线的评测报告")

    saved = BaselineStore().save_baseline(report, scope=req.scope)
    _audit_eval(container, ctx, "eval.baseline.saved", scope=req.scope, run_id=report.get("run_id"))
    return {"status": "ok", "scope": req.scope, "baseline": saved}


@router.get("/reports/latest")
async def eval_latest_report():
    report = EvalReporter().load_latest()
    if report is None:
        raise HTTPException(status_code=404, detail="尚无评测报告")
    return report


@router.get("/reports")
async def eval_list_reports(limit: int = Query(default=20, ge=1, le=100)):
    return {"reports": EvalReporter().list_runs(limit=limit)}


@router.get("/reports/{run_id}")
async def eval_report_by_id(run_id: str):
    if run_id == "latest":
        return await eval_latest_report()
    report = EvalReporter().load_run(run_id)
    if report is None:
        raise HTTPException(status_code=404, detail=f"报告不存在: {run_id}")
    return report


@router.get("/trend")
async def eval_trend():
    reporter = EvalReporter()
    baseline_store = BaselineStore()
    latest = reporter.load_latest()
    if latest is None:
        raise HTTPException(status_code=404, detail="尚无评测报告，请先 POST /eval/run")
    trend: dict[str, Any] = baseline_store.compare(latest)
    trend["latest_run_id"] = latest.get("run_id")
    trend["latest_pass_rate"] = latest.get("pass_rate")
    return trend
