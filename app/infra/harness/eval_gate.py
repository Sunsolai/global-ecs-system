"""Finetune 发布门禁 - 微调完成后触发 Harness 评测."""

from typing import Any

from app.composition import Container
from app.config import settings
from app.infra.harness.baseline import BaselineStore
from app.infra.harness.runner import run_evaluation


async def apply_finetune_eval_gate(container: Container, job: Any) -> Any:
    """微调任务完成后跑 Harness 门禁，更新 ab_compare 并按结果阻断."""
    from app.contexts.finetune.domain.job import FinetuneJob, JobStatus

    if not settings.eval_gate_enabled:
        job.ab_compare = job.ab_compare or {
            "gate_passed": True,
            "skipped": True,
            "reason": "eval gate disabled",
        }
        return job

    baseline = BaselineStore().load_baseline()
    baseline_rate = float(baseline.get("pass_rate", 100.0)) if baseline else 100.0

    suite_mode = settings.eval_gate_suite
    report = await run_evaluation(
        container,
        suite=True,
        suite_mode=suite_mode,
        save_report=True,
        compare_baseline=True,
        parallelism=settings.eval_parallelism,
    )

    candidate_rate = float(report.get("pass_rate", 0.0))
    regression = report.get("regression") or {}
    regressed = bool(regression.get("regressed", False))
    advisory_stats = (report.get("by_context") or {}).get("advisory", {})
    advisory_rate = float(advisory_stats.get("pass_rate", candidate_rate))

    gate_passed = (
        candidate_rate >= settings.eval_gate_min_pass_rate
        and advisory_rate >= settings.eval_gate_min_pass_rate
        and not regressed
    )

    job.ab_compare = {
        "baseline_pass_rate": baseline_rate,
        "candidate_pass_rate": candidate_rate,
        "advisory_pass_rate": advisory_rate,
        "delta": round(candidate_rate - baseline_rate, 2),
        "regressed": regressed,
        "harness_run_id": report.get("run_id"),
        "gate_passed": gate_passed,
        "suite_mode": suite_mode,
        "mean_reward_score": report.get("mean_reward_score"),
    }

    if gate_passed:
        job.status = JobStatus.COMPLETED
    else:
        job.mark_blocked(job.ab_compare)

    return job


async def rerun_finetune_eval_gate(container: Container, job: Any) -> Any:
    """手动重跑微调任务的 Harness 门禁."""
    return await apply_finetune_eval_gate(container, job)
