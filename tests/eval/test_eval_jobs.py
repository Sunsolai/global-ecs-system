"""Harness EvalJob 与异步 API 测试."""

import pytest

from app.infra.harness.job_runner import execute_eval_job
from app.infra.harness.job_store import EvalJobStore


@pytest.mark.asyncio
async def test_eval_job_sync_via_api(client) -> None:
    resp = client.post(
        "/eval/jobs",
        json={"suite": "advisory", "async_run": False, "save_report": False, "compare_baseline": False},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "completed"
    assert body["report"]["passed"] == body["report"]["total"]


@pytest.mark.asyncio
async def test_eval_job_async_lifecycle(container) -> None:
    store = EvalJobStore()
    job = store.create(
        suite="advisory",
        industry_id="travel_gear",
        triggered_by="pytest",
    )
    await execute_eval_job(
        job.id,
        container,
        suite="advisory",
        save_report=False,
        compare_baseline=False,
    )
    saved = store.load(job.id)
    assert saved is not None
    assert saved.status == "completed"
    assert saved.pass_rate == 100.0
    assert saved.total >= 5


def test_eval_jobs_list(client) -> None:
    client.post(
        "/eval/jobs",
        json={"suite": "advisory", "async_run": False, "save_report": False},
    )
    resp = client.get("/eval/jobs?limit=5")
    assert resp.status_code == 200
    jobs = resp.json()["jobs"]
    assert isinstance(jobs, list)
    assert len(jobs) >= 1


def test_eval_reports_list(client) -> None:
    client.post(
        "/eval/jobs",
        json={"suite": "advisory", "async_run": False, "save_report": True},
    )
    resp = client.get("/eval/reports?limit=5")
    assert resp.status_code == 200
    reports = resp.json()["reports"]
    assert isinstance(reports, list)


@pytest.mark.asyncio
async def test_eval_parallelism_smoke(container, project_root) -> None:
    from app.infra.harness.runner import run_evaluation

    report = await run_evaluation(
        container,
        cases_path=project_root / "eval" / "cases.yaml",
        save_report=False,
        compare_baseline=False,
        suite=True,
        suite_mode="smoke",
        parallelism=2,
        case_ids=["creative_generate", "creative_compliance", "sdd_pipeline", "videoclip_project_clip"],
    )
    assert report["total"] == 4
    assert report["passed"] == 4
