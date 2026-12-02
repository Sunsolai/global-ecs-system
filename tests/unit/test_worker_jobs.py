"""平台任务领取、幂等与失败重试."""



from pathlib import Path  # 导入路径



from app.infra.jobs.runner import process_job  # 导入单任务执行

from app.infra.jobs.service import PlatformJobService  # 导入任务服务

from app.infra.persistence.engine import Database  # 导入数据库





class _Bus:

    async def publish(self, topic: str, payload: dict):

        return payload





async def _service(tmp_path: Path) -> tuple[PlatformJobService, Database]:

    import app.infra.jobs.models  # noqa: F401  注册任务表



    db = Database(f"sqlite+aiosqlite:///{tmp_path / 'jobs.db'}")

    await db.create_all()

    return PlatformJobService(db), db





async def test_completed_job_is_not_executed_twice(tmp_path: Path) -> None:

    jobs, db = await _service(tmp_path)

    try:

        job = await jobs.enqueue(tenant_id="t", topic="demo", payload={"n": 1}, resource_id="r", event_bus=_Bus())

        calls = {"n": 0}



        async def handler(claimed):

            calls["n"] += 1

            return {"echo": claimed.payload}



        assert await process_job(jobs, "t", job.id, handler, max_attempts=3) == "completed"

        assert await process_job(jobs, "t", job.id, handler, max_attempts=3) == "skipped"

        assert calls["n"] == 1

        stored = await jobs.get("t", job.id)

        assert stored is not None

        assert stored.status == "completed"

        assert stored.result == {"echo": {"n": 1}}

    finally:

        await db.dispose()





async def test_failure_returns_to_pending_until_max_attempts(tmp_path: Path) -> None:

    jobs, db = await _service(tmp_path)

    try:

        job = await jobs.enqueue(tenant_id="t", topic="demo", payload={}, resource_id="", event_bus=_Bus())



        async def handler(_claimed):

            raise RuntimeError("boom")



        assert await process_job(jobs, "t", job.id, handler, max_attempts=2) == "failed"

        first = await jobs.get("t", job.id)

        assert first is not None

        assert first.status == "pending"

        assert first.attempts == 1

        assert "boom" in first.error

        assert await process_job(jobs, "t", job.id, handler, max_attempts=2) == "failed"

        second = await jobs.get("t", job.id)

        assert second is not None

        assert second.status == "failed"

        assert second.attempts == 2

    finally:

        await db.dispose()
