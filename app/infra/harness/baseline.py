"""回归基线存储与趋势对比 — 支持 global + 分 context 分层基线."""

import json

from datetime import datetime, timezone

from pathlib import Path

from typing import Any

from app.config import settings


GLOBAL_SCOPE = "global"


class BaselineStore:
    """管理评测基线与历史 run 的趋势对比."""

    def __init__(self, base_dir: Path | None = None) -> None:
        root = base_dir or settings.eval_baseline_dir
        self.base_dir = root
        self.baseline_path = root / "baseline.json"
        self.runs_dir = root / "runs"

    def ensure_dirs(self) -> None:
        self.base_dir.mkdir(parents=True, exist_ok=True)
        (self.base_dir / GLOBAL_SCOPE).mkdir(parents=True, exist_ok=True)
        self.runs_dir.mkdir(parents=True, exist_ok=True)

    def _scope_path(self, scope: str) -> Path:
        if scope == GLOBAL_SCOPE:
            return self.base_dir / GLOBAL_SCOPE / "baseline.json"
        return self.base_dir / scope / "baseline.json"

    @staticmethod
    def _build_payload(report: dict[str, Any], *, scope: str | None = None) -> dict[str, Any]:
        results = report.get("results", [])
        if scope and scope != GLOBAL_SCOPE:
            results = [item for item in results if item.get("context") == scope]
            passed = sum(1 for item in results if item.get("passed"))
            total = len(results)
            pass_rate = round(passed / total * 100, 1) if total else 0.0
        else:
            passed = report.get("passed", 0)
            total = report.get("total", 0)
            pass_rate = report.get("pass_rate", 0.0)

        return {
            "scope": scope or GLOBAL_SCOPE,
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "run_id": report.get("run_id"),
            "pass_rate": pass_rate,
            "total": total,
            "passed": passed,
            "case_results": {item["case_id"]: item["passed"] for item in results},
        }

    def load_baseline(self, scope: str = GLOBAL_SCOPE) -> dict[str, Any] | None:
        path = self._scope_path(scope)
        if scope != GLOBAL_SCOPE and not path.exists():
            legacy = self.base_dir / "baseline.json"
            if scope == GLOBAL_SCOPE and legacy.exists():
                return json.loads(legacy.read_text(encoding="utf-8"))
        if not path.exists():
            if scope == GLOBAL_SCOPE and self.baseline_path.exists():
                return json.loads(self.baseline_path.read_text(encoding="utf-8"))
            return None
        return json.loads(path.read_text(encoding="utf-8"))

    def save_baseline(self, report: dict[str, Any], scope: str = GLOBAL_SCOPE) -> dict[str, Any]:
        self.ensure_dirs()
        payload = self._build_payload(report, scope=scope)
        path = self._scope_path(scope)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        if scope == GLOBAL_SCOPE:
            self.baseline_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return payload

    def save_all_baselines(self, report: dict[str, Any]) -> dict[str, Any]:
        saved = {"global": self.save_baseline(report, GLOBAL_SCOPE)}
        for ctx in (report.get("by_context") or {}):
            saved[ctx] = self.save_baseline(report, ctx)
        return saved

    def save_run(self, report: dict[str, Any]) -> Path:
        self.ensure_dirs()
        run_id = report.get("run_id", datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))
        path = self.runs_dir / f"{run_id}.json"
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def _compare_scope(self, report: dict[str, Any], scope: str) -> dict[str, Any]:
        baseline = self.load_baseline(scope)
        if baseline is None:
            return {
                "scope": scope,
                "has_baseline": False,
                "baseline_pass_rate": None,
                "delta_pass_rate": None,
                "regressed": False,
                "case_regressions": [],
                "message": f"{scope} 尚无基线",
            }

        if scope == GLOBAL_SCOPE:
            current_rate = float(report.get("pass_rate", 0.0))
            current_cases = {item["case_id"]: item["passed"] for item in report.get("results", [])}
        else:
            ctx_stats = (report.get("by_context") or {}).get(scope, {})
            current_rate = float(ctx_stats.get("pass_rate", 0.0))
            current_cases = {
                item["case_id"]: item["passed"]
                for item in report.get("results", [])
                if item.get("context") == scope
            }

        baseline_rate = float(baseline.get("pass_rate", 0.0))
        delta = round(current_rate - baseline_rate, 2)
        baseline_cases = baseline.get("case_results", {})
        regressions = [
            case_id
            for case_id, was_pass in baseline_cases.items()
            if was_pass and not current_cases.get(case_id, False)
        ]
        regressed = delta < -settings.eval_regression_warn_pct or len(regressions) > 0
        return {
            "scope": scope,
            "has_baseline": True,
            "baseline_pass_rate": baseline_rate,
            "baseline_run_id": baseline.get("run_id"),
            "baseline_saved_at": baseline.get("saved_at"),
            "delta_pass_rate": delta,
            "regressed": regressed,
            "case_regressions": regressions,
            "message": "检测到回归" if regressed else "相对基线稳定",
        }

    def compare(self, report: dict[str, Any]) -> dict[str, Any]:
        global_trend = self._compare_scope(report, GLOBAL_SCOPE)
        by_context = {
            ctx: self._compare_scope(report, ctx)
            for ctx in (report.get("by_context") or {})
        }
        regressed = global_trend.get("regressed", False) or any(
            item.get("regressed") for item in by_context.values()
        )
        return {
            **global_trend,
            "by_context": by_context,
            "regressed": regressed,
            "message": "检测到回归" if regressed else global_trend.get("message", "相对基线稳定"),
        }
