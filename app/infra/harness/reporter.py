"""评测报告持久化与读取."""





import json  # 导入 JSON 模块

from datetime import datetime, timezone  # 导入时间

from pathlib import Path  # 导入路径

from typing import Any  # 导入类型注解





from app.config import settings  # 导入全局配置





# 评测报告写入 data/eval_reports 并支持读取最新报告

class EvalReporter:

    # 指定报告输出目录

    def __init__(self, report_dir: Path | None = None) -> None:

        self.report_dir = report_dir or settings.eval_report_dir  # 报告目录



    # 确保报告目录存在

    def ensure_dirs(self) -> None:

        self.report_dir.mkdir(parents=True, exist_ok=True)  # 创建目录



    # 持久化完整报告并返回文件路径

    def save(self, report: dict[str, Any]) -> Path:

        self.ensure_dirs()  # 确保目录

        run_id = report.get("run_id") or datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # run 标识

        report.setdefault("run_id", run_id)  # 补全 run_id

        report.setdefault("saved_at", datetime.now(timezone.utc).isoformat())  # 补全保存时间

        path = self.report_dir / f"{run_id}.json"  # 报告文件路径

        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")  # 写入 JSON

        latest = self.report_dir / "latest.json"  # 最新报告指针

        latest.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")  # 同步 latest

        return path



    # 读取最新报告

    def load_latest(self) -> dict[str, Any] | None:

        latest = self.report_dir / "latest.json"  # latest 路径

        if not latest.exists():  # 尚无报告

            return None

        return json.loads(latest.read_text(encoding="utf-8"))  # 解析 JSON



    # 按 run_id 读取历史报告

    def load_run(self, run_id: str) -> dict[str, Any] | None:

        path = self.report_dir / f"{run_id}.json"  # 指定 run 文件

        if not path.exists():  # 不存在

            return None

        return json.loads(path.read_text(encoding="utf-8"))  # 解析 JSON



    def list_runs(self, *, limit: int = 20) -> list[dict[str, Any]]:

        """按时间倒序列出历史报告摘要（不含 latest.json）."""

        self.ensure_dirs()

        paths = sorted(

            (p for p in self.report_dir.glob("*.json") if p.name != "latest.json"),

            key=lambda item: item.stat().st_mtime,

            reverse=True,

        )

        summaries: list[dict[str, Any]] = []

        for path in paths[:limit]:

            try:

                report = json.loads(path.read_text(encoding="utf-8"))

            except json.JSONDecodeError:

                continue

            summaries.append(

                {

                    "run_id": report.get("run_id"),

                    "timestamp": report.get("timestamp"),

                    "suite_mode": report.get("suite_mode"),

                    "total": report.get("total"),

                    "passed": report.get("passed"),

                    "pass_rate": report.get("pass_rate"),

                    "duration_ms": report.get("duration_ms"),

                }

            )

        return summaries

