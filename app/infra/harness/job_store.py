"""Harness 异步评测任务存储."""

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from app.config import settings

JobStatus = Literal["pending", "running", "completed", "failed"]
JobSuite = Literal["smoke", "full", "industry", "advisory"]


@dataclass
class EvalJob:
    """异步评测任务快照."""

    id: str
    status: JobStatus = "pending"
    suite: JobSuite = "full"
    industry_id: str = ""
    triggered_by: str = ""
    tenant_id: str = ""
    total: int = 0
    passed: int = 0
    pass_rate: float = 0.0
    run_id: str = ""
    report_path: str = ""
    error: str = ""
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    completed_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class EvalJobStore:
    """基于 JSON 文件的 EvalJob 持久化."""

    def __init__(self, base_dir: Path | None = None) -> None:
        self.base_dir = base_dir or settings.eval_job_dir

    def ensure_dirs(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path_for(self, job_id: str) -> Path:
        return self.base_dir / f"{job_id}.json"

    def create(
        self,
        *,
        suite: JobSuite,
        industry_id: str,
        triggered_by: str,
        tenant_id: str = "",
    ) -> EvalJob:
        self.ensure_dirs()
        job = EvalJob(
            id=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + f"-{uuid.uuid4().hex[:6]}",
            suite=suite,
            industry_id=industry_id,
            triggered_by=triggered_by,
            tenant_id=tenant_id,
        )
        self.save(job)
        return job

    def save(self, job: EvalJob) -> None:
        self.ensure_dirs()
        self._path_for(job.id).write_text(
            json.dumps(job.to_dict(), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def load(self, job_id: str) -> EvalJob | None:
        path = self._path_for(job_id)
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return EvalJob(**data)

    def update(self, job_id: str, **fields: Any) -> EvalJob | None:
        job = self.load(job_id)
        if job is None:
            return None
        for key, value in fields.items():
            if hasattr(job, key):
                setattr(job, key, value)
        self.save(job)
        return job

    def mark_running(self, job_id: str) -> EvalJob | None:
        return self.update(job_id, status="running")

    def mark_completed(self, job_id: str, report: dict[str, Any]) -> EvalJob | None:
        return self.update(
            job_id,
            status="completed",
            total=int(report.get("total", 0)),
            passed=int(report.get("passed", 0)),
            pass_rate=float(report.get("pass_rate", 0.0)),
            run_id=str(report.get("run_id", "")),
            report_path=str(report.get("report_path", "")),
            completed_at=datetime.now(timezone.utc).isoformat(),
            error="",
        )

    def mark_failed(self, job_id: str, error: str) -> EvalJob | None:
        return self.update(
            job_id,
            status="failed",
            error=error[:500],
            completed_at=datetime.now(timezone.utc).isoformat(),
        )

    def list_jobs(self, *, limit: int = 20) -> list[dict[str, Any]]:
        self.ensure_dirs()
        paths = sorted(
            self.base_dir.glob("*.json"),
            key=lambda item: item.stat().st_mtime,
            reverse=True,
        )
        jobs: list[dict[str, Any]] = []
        for path in paths[:limit]:
            try:
                jobs.append(json.loads(path.read_text(encoding="utf-8")))
            except json.JSONDecodeError:
                continue
        return jobs
