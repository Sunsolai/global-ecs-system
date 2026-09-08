"""Harness 异步评测任务调度."""

import asyncio
import logging
from typing import Any

from app.composition import Container
from app.config import settings
from app.infra.harness.job_store import EvalJobStore, JobSuite
from app.infra.harness.runner import run_evaluation

logger = logging.getLogger(__name__)

_running_tasks: dict[str, asyncio.Task[Any]] = {}


def _resolve_suite_params(suite: JobSuite) -> dict[str, Any]:
    if suite == "advisory":
        return {"suite": False, "suite_mode": None}
    return {"suite": True, "suite_mode": suite}


async def execute_eval_job(
    job_id: str,
    container: Container,
    *,
    suite: JobSuite,
    save_report: bool = True,
    compare_baseline: bool = True,
) -> None:
    """在后台执行评测任务并更新 Job 状态."""
    store = EvalJobStore()
    store.mark_running(job_id)
    params = _resolve_suite_params(suite)
    try:
        report = await run_evaluation(
            container,
            save_report=save_report,
            compare_baseline=compare_baseline,
            parallelism=settings.eval_parallelism,
            **params,
        )
        store.mark_completed(job_id, report)
    except Exception as exc:
        logger.exception("EvalJob %s failed", job_id)
        store.mark_failed(job_id, str(exc))


def schedule_eval_job(
    job_id: str,
    container: Container,
    *,
    suite: JobSuite,
    save_report: bool = True,
    compare_baseline: bool = True,
) -> asyncio.Task[Any]:
    """调度后台评测任务."""
    task = asyncio.create_task(
        execute_eval_job(
            job_id,
            container,
            suite=suite,
            save_report=save_report,
            compare_baseline=compare_baseline,
        ),
        name=f"eval-job-{job_id}",
    )
    _running_tasks[job_id] = task

    def _cleanup(done: asyncio.Task[Any]) -> None:
        _running_tasks.pop(job_id, None)
        if done.cancelled():
            EvalJobStore().mark_failed(job_id, "任务已取消")
        elif done.exception() is not None:
            EvalJobStore().mark_failed(job_id, str(done.exception()))

    task.add_done_callback(_cleanup)
    return task


def is_job_running(job_id: str) -> bool:
    task = _running_tasks.get(job_id)
    return task is not None and not task.done()
