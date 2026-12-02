"""评测闭环 - 规则断言 + LLM-as-Judge + Grounding + 回归基线."""





import time  # 导入计时

import uuid  # 导入 UUID 生成

import asyncio  # 导入异步并发

from dataclasses import dataclass, field  # 导入数据类及字段工厂

from datetime import datetime, timezone  # 导入 UTC 时间

from pathlib import Path  # 导入路径处理模块

from typing import Any  # 导入任意类型注解





import yaml  # 导入 YAML 解析库





from app.composition import Container  # 导入依赖容器类型

from app.config import settings  # 导入全局配置

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.harness.baseline import BaselineStore  # 导入基线存储

from app.infra.harness.context_runner import ContextCaseRunner  # 导入多上下文执行器

from app.infra.harness.grounding import GroundingChecker  # 导入 grounding 检查器

from app.infra.harness.judge import LLMJudge  # 导入 LLM 裁判

from app.infra.harness.rubric_registry import get_rubric_registry  # 导入 rubric 注册表

from app.infra.harness.reporter import EvalReporter  # 导入报告器

from app.infra.harness.response_checks import check_response_expectations  # 导入响应断言

from app.infra.harness.reward_store import RewardStore  # 导入奖励落盘

from app.infra.harness.reflection import OfflineReflector  # 导入离线反思

from app.infra.harness.schema import validate_cases  # 导入用例校验

from app.infra.harness.suite_loader import load_suite_cases  # 导入套件加载





# 单条评测用例的执行结果

@dataclass

class EvalResult:

    case_id: str  # 用例 ID

    passed: bool  # 是否通过

    context: str = "advisory"  # 所属限界上下文

    tags: list[str] = field(default_factory=lambda: ["smoke"])  # 用例标签

    severity: str = "blocker"  # 严重级别

    checks: dict[str, bool] = field(default_factory=dict)  # 各项检查项结果

    judge_score: float | None = None  # LLM 裁判分数（聚合 reward）

    judge_reason: str = ""  # 裁判理由

    grounding_reason: str = ""  # grounding 说明

    answer_preview: str = ""  # 回答预览（截断）

    error: str = ""  # 错误信息（如有）

    query: str = ""  # 原始 query（奖励回流）

    reference_answer: str = ""  # 参考答案（golden / correctness）

    grader_scores: dict[str, Any] = field(default_factory=dict)  # 多维分数

    reward_score: float | None = None  # 加权奖励分

    reward_breakdown: dict[str, float] = field(default_factory=dict)  # 奖励分项





# 评测运行器：加载用例并批量执行

class EvalRunner:

    # 注入容器、用例路径及可选组件

    def __init__(

        self,

        container: Container,

        cases_path: Path,

        *,

        cases: list[dict[str, Any]] | None = None,

        suite_mode: str | None = None,

        judge: LLMJudge | None = None,

        grounding: GroundingChecker | None = None,

        baseline: BaselineStore | None = None,

        reporter: EvalReporter | None = None,

        context_runner: ContextCaseRunner | None = None,

    ) -> None:

        self.container = container  # 保存依赖容器

        self.cases_path = cases_path  # 用例文件路径

        self.suite_mode = suite_mode or settings.eval_suite  # 本次套件模式

        if cases is not None:

            self.cases = cases  # 外部注入用例列表（全套件）

        else:

            raw = yaml.safe_load(cases_path.read_text(encoding="utf-8")).get("cases", [])

            self.cases = validate_cases(raw, source=str(cases_path))

        self.judge = judge or LLMJudge(container.llm)  # LLM 裁判

        self.grounding = grounding or GroundingChecker()  # grounding 检查器

        self.baseline = baseline or BaselineStore()  # 基线存储

        self.reporter = reporter or EvalReporter()  # 报告器

        self.context_runner = context_runner or ContextCaseRunner(container)  # 多上下文执行器



    # 运行全部或指定 ID 的评测用例并汇总报告

    async def run_all(

        self,

        *,

        case_ids: list[str] | None = None,

        save_report: bool = True,

        compare_baseline: bool = True,

        parallelism: int | None = None,

    ) -> dict[str, Any]:

        started = time.monotonic()

        selected = self._select_cases(case_ids)  # 筛选用例

        results = await self._run_cases(selected, parallelism)  # 执行用例

        passed = sum(1 for r in results if r.passed)  # 统计通过数

        total = len(results)  # 总用例数

        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # 本次 run 标识



        report: dict[str, Any] = {

            "run_id": run_id,

            "timestamp": datetime.now(timezone.utc).isoformat(),

            "cases_path": str(self.cases_path),

            "suite_mode": self.suite_mode,

            "llm_mode": self.container.llm.mode,

            "judge_mode": self.judge.mode,

            "total": total,

            "passed": passed,

            "failed": total - passed,

            "pass_rate": round(passed / total * 100, 1) if total else 0.0,

            "results": [self._result_to_dict(r) for r in results],

            "by_context": self._summarize_by_context(results),

        }



        if compare_baseline:  # 与基线对比趋势

            report["regression"] = self.baseline.compare(report)



        if save_report:  # 持久化报告

            report["report_path"] = str(self.reporter.save(report))



        if settings.eval_baseline_auto_save and self.baseline.load_baseline() is None and passed == total and total > 0:

            report["baseline_initialized"] = self.baseline.save_all_baselines(report)  # 首次全通过固化分层基线



        elapsed = time.monotonic() - started

        report["duration_ms"] = round(elapsed * 1000, 2)

        self.container.metrics.inc("eval.runs.total")

        self.container.metrics.observe("eval.run.duration", elapsed)

        for result in results:

            self.container.metrics.inc(

                "eval.cases.total",

                labels={"context": result.context, "passed": str(result.passed).lower()},

            )



        self.baseline.save_run(report)  # 保存 run 快照

        reward_path = RewardStore().write_from_report(report)
        if reward_path is not None:
            report["reward_path"] = str(reward_path)

        reflection_path = await OfflineReflector(self.container.llm).reflect_failures(report)
        if reflection_path is not None:
            report["reflection_path"] = str(reflection_path)

        reward_scores = [
            float(r.reward_score)
            for r in results
            if r.reward_score is not None
        ]
        if reward_scores:
            report["mean_reward_score"] = round(sum(reward_scores) / len(reward_scores), 2)

        return report



    # 按 case_ids 筛选用例，空则全量

    def _select_cases(self, case_ids: list[str] | None) -> list[dict[str, Any]]:

        if not case_ids:  # 未指定则全量

            return self.cases

        wanted = set(case_ids)  # 目标 ID 集合

        return [c for c in self.cases if c.get("id") in wanted]



    async def _run_cases(

        self,

        cases: list[dict[str, Any]],

        parallelism: int | None = None,

    ) -> list[EvalResult]:

        """受控并发执行：纯 advisory 串行，契约用例可并行."""

        workers = max(1, parallelism or settings.eval_parallelism)

        if workers <= 1 or len(cases) <= 1:
            return [await self._run_case(case) for case in cases]

        # 并行仅用于契约/API 用例；含 orchestrator 的纯 advisory 仍整体串行
        orchestrator_cases = [
            case for case in cases
            if case.get("context", "advisory") == "advisory"
            and not case.get("steps")
            and not case.get("path")
        ]
        contract_cases = [case for case in cases if case not in orchestrator_cases]

        results_map: dict[str, EvalResult] = {}
        for case in orchestrator_cases:
            result = await self._run_case(case)
            results_map[case["id"]] = result

        if contract_cases:
            sem = asyncio.Semaphore(workers)

            async def _run_contract(case: dict[str, Any]) -> tuple[str, EvalResult]:
                async with sem:
                    return case["id"], await self._run_case(case)

            pairs = await asyncio.gather(*[_run_contract(case) for case in contract_cases])
            for case_id, result in pairs:
                results_map[case_id] = result

        return [results_map[case["id"]] for case in cases]



    # 执行单条评测用例

    async def _run_case(self, case: dict[str, Any]) -> EvalResult:

        context = case.get("context", "advisory")

        if context == "advisory" and not case.get("steps") and not case.get("path"):

            return await self._run_advisory_case(case)

        return await self._run_context_case(case)



    async def _run_advisory_case(self, case: dict[str, Any]) -> EvalResult:

        case_id = case["id"]  # 读取用例 ID

        query = case["query"]  # 用户 query

        session_id = f"eval-{case_id}-{uuid.uuid4().hex[:8]}"  # 生成独立评测会话 ID



        try:

            ctx = RequestContext(tenant_id="eval", user_id="eval_user", session_id=session_id)  # 评测租户隔离

            result = await self.container.orchestrator.run(ctx, query)  # 调用编排器

            checks = self._check_rules(case.get("expectations", {}), result.answer, result.tool_trace)  # 规则断言



            expectations = case.get("expectations", {})

            grounding = self.grounding.check(  # grounding 检查

                answer=result.answer,

                tool_trace=result.tool_trace,

                product_cards=result.product_cards,

            )

            checks["grounding"] = grounding.passed  # 写入 checks



            judge = await self.judge.score(  # OpenJudge 风格多维评分

                query=query,

                answer=result.answer,

                tool_trace=result.tool_trace,

                rubric=str(expectations.get("judge_rubric", "")),

                context="advisory",

                expectations=expectations,

                reference_response=str(
                    expectations.get("reference_answer")
                    or expectations.get("ground_truth")
                    or ""
                ),

            )

            checks["llm_judge"] = judge.passed  # 写入 checks



            passed = all(checks.values())  # 全部检查项通过才算通过

            return EvalResult(

                case_id=case_id,

                passed=passed,

                context="advisory",

                tags=list(case.get("tags", ["smoke"])),

                severity=str(case.get("severity", "blocker")),

                checks=checks,

                judge_score=judge.score,

                judge_reason=judge.reason,

                grounding_reason=grounding.reason,

                answer_preview=result.answer[:300],

                query=query,

                reference_answer=str(
                    expectations.get("reference_answer")
                    or expectations.get("ground_truth")
                    or ""
                ),

                grader_scores=dict(judge.grader_scores or {}),

                reward_score=judge.score,

                reward_breakdown=dict(judge.reward_breakdown or {}),

            )

        except Exception as exc:

            return EvalResult(case_id, False, context="advisory", error=str(exc))  # 异常时标记失败



    async def _run_context_case(self, case: dict[str, Any]) -> EvalResult:

        case_id = case["id"]

        ctx_name = str(case.get("context", "unknown"))

        query = case.get("query") or f"{ctx_name}:{case_id}"

        try:

            outcome = await self.context_runner.run(case)

            if outcome.error:

                return EvalResult(case_id=case_id, passed=False, context=ctx_name, error=outcome.error)

            expectations = case.get("expectations", {})

            checks = check_response_expectations(

                status_code=outcome.status_code,

                body=outcome.body,

                expectations=expectations,

            )

            rubric_cfg = get_rubric_registry().resolve(ctx_name, expectations)
            rubric = rubric_cfg["rubric"]
            enforce_judge = (
                bool(expectations.get("judge_rubric"))
                or bool(expectations.get("enforce_judge"))
                or bool(rubric_cfg.get("enforce_on_contract"))
            )

            grader_scores: dict[str, Any] = {}
            reward_breakdown: dict[str, float] = {}
            reward_score = None
            reference_answer = str(
                expectations.get("reference_answer")
                or expectations.get("ground_truth")
                or ""
            )

            if enforce_judge and settings.eval_judge_enabled:
                judge = await self.judge.score(
                    query=query,
                    answer=outcome.answer,
                    tool_trace=outcome.tool_trace,
                    rubric=rubric,
                    context=ctx_name,
                    expectations=expectations,
                    reference_response=reference_answer,
                )
                checks["llm_judge"] = judge.passed
                judge_score = judge.score
                judge_reason = judge.reason
                grader_scores = dict(judge.grader_scores or {})
                reward_breakdown = dict(judge.reward_breakdown or {})
                reward_score = judge.score
            else:
                checks["llm_judge"] = True
                judge_score = None
                judge_reason = "契约用例默认跳过 Judge"

            grounding = self.grounding.check_context(
                context=ctx_name,
                answer=outcome.answer,
                body=outcome.body if isinstance(outcome.body, dict) else {"items": outcome.body},
                tool_trace=outcome.tool_trace,
                expectations=expectations,
            )

            if grounding.applicable:

                checks["grounding"] = grounding.passed

            passed = all(checks.values())

            return EvalResult(

                case_id=case_id,

                passed=passed,

                context=ctx_name,

                tags=list(case.get("tags", ["smoke"])),

                severity=str(case.get("severity", "blocker")),

                checks=checks,

                judge_score=judge_score,

                judge_reason=judge_reason,

                grounding_reason=grounding.reason,

                answer_preview=outcome.answer[:300],

                query=str(query),

                reference_answer=reference_answer,

                grader_scores=grader_scores,

                reward_score=reward_score,

                reward_breakdown=reward_breakdown,

            )

        except Exception as exc:

            return EvalResult(case_id, False, context=ctx_name, error=str(exc))



    @staticmethod

    def _summarize_by_context(results: list[EvalResult]) -> dict[str, dict[str, Any]]:

        summary: dict[str, dict[str, Any]] = {}

        for result in results:

            bucket = summary.setdefault(result.context, {"total": 0, "passed": 0})

            bucket["total"] += 1

            if result.passed:

                bucket["passed"] += 1

        for bucket in summary.values():

            total = bucket["total"]

            passed = bucket["passed"]

            bucket["pass_rate"] = round(passed / total * 100, 1) if total else 0.0

        return summary



    # 根据期望配置校验回答与工具调用（规则断言）

    def _check_rules(self, exp: dict[str, Any], answer: str, trace: list[dict[str, Any]]) -> dict[str, bool]:

        checks: dict[str, bool] = {}  # 检查结果字典

        called = {t["tool"] for t in trace}  # 已调用工具名称集合



        if "must_contain" in exp:  # 必须包含关键词

            checks["must_contain"] = all(k in answer for k in exp["must_contain"])



        if "must_not_contain" in exp:  # 不得包含关键词

            checks["must_not_contain"] = all(k not in answer for k in exp["must_not_contain"])



        if "must_call_tool" in exp:  # 必须调用指定工具

            tool = exp["must_call_tool"]

            checks["must_call_tool"] = tool in called or (tool == "search_products" and "product_search" in called)  # 兼容别名



        if "no_hallucination_on_tool_error" in exp:  # 工具错误时不得编造

            error_calls = [t for t in trace if t.get("status") in ("error", "timeout")]  # 失败工具调用

            if error_calls:  # 确有失败时才断言

                checks["no_hallucination_on_tool_error"] = "编造" not in answer

            else:  # 无失败则视为通过

                checks["no_hallucination_on_tool_error"] = True



        return checks  # 返回各项规则检查结果



    # 将 EvalResult 转为可序列化 dict

    @staticmethod

    def _result_to_dict(result: EvalResult) -> dict[str, Any]:

        return {

            "case_id": result.case_id,

            "context": result.context,

            "tags": result.tags,

            "severity": result.severity,

            "passed": result.passed,

            "checks": result.checks,

            "judge_score": result.judge_score,

            "judge_reason": result.judge_reason,

            "grounding_reason": result.grounding_reason,

            "answer_preview": result.answer_preview,

            "error": result.error,

            "query": result.query,

            "reference_answer": result.reference_answer,

            "grader_scores": result.grader_scores,

            "reward_score": result.reward_score,

            "reward_breakdown": result.reward_breakdown,

        }





# 默认 eval 用例路径：优先行业包，回退 eval/cases.yaml

def default_cases_path() -> Path:

    try:

        from app.infra.industry import get_active_industry

        path = get_active_industry().eval_cases_path

        if path.is_file():

            return path

    except RuntimeError:

        pass

    return Path(__file__).resolve().parents[3] / "eval" / "cases.yaml"





# 便捷入口：创建容器（可选）并运行评测

async def run_evaluation(

    container: Container | None = None,

    *,

    cases_path: Path | None = None,

    case_ids: list[str] | None = None,

    save_report: bool = True,

    compare_baseline: bool = True,

    suite: bool = False,

    suite_mode: str | None = None,

    parallelism: int | None = None,

) -> dict[str, Any]:

    if container is None:  # 未传入容器时自行创建

        from app.composition import create_container  # 延迟导入避免循环依赖

        container = await create_container()  # 初始化容器



    path = cases_path or default_cases_path()  # 定位用例文件

    cases = load_suite_cases(path, mode=suite_mode) if suite else None

    return await EvalRunner(container, path, cases=cases, suite_mode=suite_mode).run_all(

        case_ids=case_ids,

        save_report=save_report,

        compare_baseline=compare_baseline,

        parallelism=parallelism,

    )

