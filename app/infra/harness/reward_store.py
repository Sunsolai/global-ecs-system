"""评测奖励信号落盘（供微调 / DPO 回流）."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import settings


class RewardStore:
    """将评测报告中的 reward 字段写成 JSONL."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = root or settings.eval_reward_dir
        self.root.mkdir(parents=True, exist_ok=True)

    def write_from_report(self, report: dict[str, Any]) -> Path | None:
        if not settings.eval_reward_write_jsonl:
            return None
        run_id = str(report.get("run_id") or "unknown")
        path = self.root / f"{run_id}.jsonl"
        lines: list[str] = []
        for item in report.get("results") or []:
            if item.get("reward_score") is None and not item.get("grader_scores"):
                continue
            record = {
                "case_id": item.get("case_id"),
                "context": item.get("context"),
                "query": item.get("query") or "",
                "response": item.get("answer_preview") or "",
                "ground_truth": item.get("reference_answer") or "",
                "grader_scores": item.get("grader_scores") or {},
                "reward_score": item.get("reward_score"),
                "passed": item.get("passed"),
                "run_id": run_id,
            }
            lines.append(json.dumps(record, ensure_ascii=False))
        path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
        return path

    def latest_path(self) -> Path | None:
        files = sorted(self.root.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
        return files[0] if files else None

    def load_records(self, path: Path | None = None) -> list[dict[str, Any]]:
        target = path or self.latest_path()
        if target is None or not target.is_file():
            return []
        records: list[dict[str, Any]] = []
        for line in target.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
        return records
