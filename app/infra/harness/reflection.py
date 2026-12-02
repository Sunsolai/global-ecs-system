"""Reflexion 风格离线失败反思（不进在线请求路径）."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.config import settings
from app.infra.llm.client import LLMClient


class ReflectionStore:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or settings.eval_reflection_dir
        self.root.mkdir(parents=True, exist_ok=True)

    def write(self, run_id: str, records: list[dict[str, Any]]) -> Path:
        path = self.root / f"{run_id}.jsonl"
        path.write_text(
            "\n".join(json.dumps(r, ensure_ascii=False) for r in records) + ("\n" if records else ""),
            encoding="utf-8",
        )
        return path


class OfflineReflector:
    """对失败用例生成短反思，供后续 SFT/DPO 使用."""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm = llm
        self.mode = settings.resolved_eval_judge_mode()
        self.store = ReflectionStore()

    async def reflect_failures(self, report: dict[str, Any]) -> Path | None:
        if not settings.eval_reflection_enabled:
            return None
        failures = [r for r in (report.get("results") or []) if not r.get("passed")]
        if not failures:
            return None

        records: list[dict[str, Any]] = []
        for item in failures:
            reflection = await self._reflect_one(item)
            records.append(
                {
                    "case_id": item.get("case_id"),
                    "context": item.get("context"),
                    "query": item.get("query") or "",
                    "answer_preview": item.get("answer_preview") or "",
                    "checks": item.get("checks") or {},
                    "judge_reason": item.get("judge_reason") or "",
                    "reward_score": item.get("reward_score"),
                    "reflection": reflection,
                    "run_id": report.get("run_id"),
                }
            )
        return self.store.write(str(report.get("run_id") or "unknown"), records)

    async def _reflect_one(self, item: dict[str, Any]) -> str:
        failed_checks = [k for k, v in (item.get("checks") or {}).items() if not v]
        if self.mode == "mock" or self.llm is None:
            parts = [
                f"失败检查项: {', '.join(failed_checks) or 'unknown'}",
                f"裁判说明: {item.get('judge_reason') or '无'}",
                "下次应：先满足契约断言与工具调用，再保证回答可 grounding。",
            ]
            return "；".join(parts)

        system = (
            "你是 Agent 自我反思模块。根据失败评测结果写 2-4 句中文反思："
            "指出错误原因，并给出下次可执行的修正策略。不要道歉，不要输出 JSON。"
        )
        user = json.dumps(
            {
                "case_id": item.get("case_id"),
                "query": item.get("query"),
                "answer_preview": item.get("answer_preview"),
                "failed_checks": failed_checks,
                "judge_reason": item.get("judge_reason"),
                "grader_scores": item.get("grader_scores"),
            },
            ensure_ascii=False,
        )
        try:
            resp = await self.llm.chat(
                [{"role": "system", "content": system}, {"role": "user", "content": user}],
                temperature=0.2,
            )
            return str(resp.get("content") or "").strip() or "反思生成空结果"
        except Exception as exc:
            return f"反思生成失败: {exc}"
