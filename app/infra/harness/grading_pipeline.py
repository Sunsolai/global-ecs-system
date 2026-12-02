"""多维打分流水线：Grader 集合 + 加权奖励聚合."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.config import settings
from app.infra.harness.graders.base import GradeInput, GraderScore
from app.infra.harness.graders.builtin import build_grader
from app.infra.harness.reward import WeightedSumAggregator, scores_to_dict
from app.infra.harness.rubric_registry import get_rubric_registry
from app.infra.llm.client import LLMClient


@dataclass
class PipelineGradeResult:
    """单条样本的多维评分与奖励."""

    grader_scores: dict[str, Any] = field(default_factory=dict)
    reward_score: float = 0.0
    reward_breakdown: dict[str, float] = field(default_factory=dict)
    reason: str = ""
    mode: str = "mock"
    passed: bool = True
    raw_scores: list[GraderScore] = field(default_factory=list)


class GradingPipeline:
    """按 rubric dimensions 运行多个 grader 并聚合 reward."""

    def __init__(self, llm: LLMClient | None = None) -> None:
        self.llm = llm
        self.mode = settings.resolved_eval_judge_mode()

    async def grade(
        self,
        *,
        query: str,
        answer: str,
        tool_trace: list[dict[str, Any]] | None = None,
        context: str = "advisory",
        expectations: dict[str, Any] | None = None,
        reference_response: str = "",
    ) -> PipelineGradeResult:
        if not settings.eval_judge_enabled or not settings.eval_reward_enabled:
            return PipelineGradeResult(
                reward_score=5.0,
                reason="多维评分已关闭",
                mode="disabled",
                passed=True,
            )

        resolved = get_rubric_registry().resolve(context, expectations)
        dimensions = resolved.get("dimensions") or {}
        if not dimensions:
            # 无 dimensions 时回退到默认四维，权重来自 DEFAULT
            from app.infra.harness.reward import DEFAULT_DIMENSION_WEIGHTS

            dimensions = {name: {"weight": weight} for name, weight in DEFAULT_DIMENSION_WEIGHTS.items()}

        exp = expectations or {}
        payload = GradeInput(
            query=query,
            response=answer,
            reference_response=reference_response
            or str(exp.get("reference_answer") or exp.get("ground_truth") or ""),
            tool_trace=list(tool_trace or []),
            context=context,
            rubric=str(resolved.get("rubric") or ""),
            extras={
                "mock_hints": resolved.get("mock_hints") or [],
                "must_contain": exp.get("must_contain") or [],
                "must_call_tool": exp.get("must_call_tool"),
            },
        )

        scores: list[GraderScore] = []
        for name in dimensions:
            try:
                grader = build_grader(name, llm=self.llm, mode=self.mode)
            except KeyError:
                continue
            scores.append(await grader.aevaluate(payload))

        weights = {
            name: float((cfg or {}).get("weight", 1.0)) if isinstance(cfg, dict) else float(cfg)
            for name, cfg in dimensions.items()
        }
        reward = WeightedSumAggregator(weights=weights).aggregate(scores)
        passed = reward.score >= settings.eval_judge_min_score
        mode = scores[0].mode if scores else self.mode
        return PipelineGradeResult(
            grader_scores=scores_to_dict(scores),
            reward_score=reward.score,
            reward_breakdown=reward.breakdown,
            reason=reward.reason or "ok",
            mode=mode,
            passed=passed,
            raw_scores=scores,
        )
