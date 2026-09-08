"""回归基线存储与趋势对比."""





import json  # 导入 JSON 模块

from datetime import datetime, timezone  # 导入时间处理

from pathlib import Path  # 导入路径

from typing import Any  # 导入类型注解





from app.config import settings  # 导入全局配置





# 管理评测基线与历史 run 的趋势对比

class BaselineStore:

    # 指定基线与报告目录

    def __init__(self, base_dir: Path | None = None) -> None:

        root = base_dir or settings.eval_baseline_dir  # 基线根目录

        self.base_dir = root  # 保存根路径

        self.baseline_path = root / "baseline.json"  # 当前基线文件

        self.runs_dir = root / "runs"  # 历史 run 目录



    # 确保目录存在

    def ensure_dirs(self) -> None:

        self.base_dir.mkdir(parents=True, exist_ok=True)  # 创建基线根目录

        self.runs_dir.mkdir(parents=True, exist_ok=True)  # 创建 runs 子目录



    # 读取当前基线，不存在时返回 None

    def load_baseline(self) -> dict[str, Any] | None:

        if not self.baseline_path.exists():  # 无基线文件

            return None

        return json.loads(self.baseline_path.read_text(encoding="utf-8"))  # 解析 JSON



    # 将某次 run 设为基线

    def save_baseline(self, report: dict[str, Any]) -> dict[str, Any]:

        self.ensure_dirs()  # 确保目录

        payload = {

            "saved_at": datetime.now(timezone.utc).isoformat(),

            "run_id": report.get("run_id"),

            "pass_rate": report.get("pass_rate"),

            "total": report.get("total"),

            "passed": report.get("passed"),

            "case_results": {

                item["case_id"]: item["passed"] for item in report.get("results", [])

            },

        }

        self.baseline_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")  # 写入基线

        return payload



    # 保存单次 run 快照

    def save_run(self, report: dict[str, Any]) -> Path:

        self.ensure_dirs()  # 确保目录

        run_id = report.get("run_id", datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ"))  # run 标识

        path = self.runs_dir / f"{run_id}.json"  # run 文件路径

        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")  # 写入完整报告

        return path



    # 将当前 run 与基线对比，产出回归趋势

    def compare(self, report: dict[str, Any]) -> dict[str, Any]:

        baseline = self.load_baseline()  # 读取基线

        if baseline is None:  # 尚无基线

            return {

                "has_baseline": False,

                "baseline_pass_rate": None,

                "delta_pass_rate": None,

                "regressed": False,

                "case_regressions": [],

                "message": "尚无基线，建议首次通过后 POST /eval/baseline 固化",

            }



        current_rate = float(report.get("pass_rate", 0.0))  # 当前通过率

        baseline_rate = float(baseline.get("pass_rate", 0.0))  # 基线通过率

        delta = round(current_rate - baseline_rate, 2)  # 差值



        baseline_cases = baseline.get("case_results", {})  # 基线各用例结果

        current_cases = {item["case_id"]: item["passed"] for item in report.get("results", [])}  # 当前各用例

        regressions = [

            case_id

            for case_id, was_pass in baseline_cases.items()

            if was_pass and not current_cases.get(case_id, False)

        ]  # 基线通过、当前失败的用例



        regressed = (

            delta < -settings.eval_regression_warn_pct

            or len(regressions) > 0

        )  # 通过率下降超阈值或用例回退



        return {

            "has_baseline": True,

            "baseline_pass_rate": baseline_rate,

            "baseline_run_id": baseline.get("run_id"),

            "baseline_saved_at": baseline.get("saved_at"),

            "delta_pass_rate": delta,

            "regressed": regressed,

            "case_regressions": regressions,

            "message": "检测到回归" if regressed else "相对基线稳定",

        }

