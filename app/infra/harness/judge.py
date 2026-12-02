"""LLM-as-Judge - 委托 OpenJudge 风格多维 GradingPipeline."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.config import settings
from app.infra.harness.grading_pipeline import GradingPipeline, PipelineGradeResult
from app.infra.llm.client import LLMClient


@dataclass
class JudgeScore:
    score: float  # 1-5 分（聚合 reward）
    passed: bool
    reason: str = ""
    mode: str = "mock"
    grader_scores: dict[str, Any] | None = None
    reward_breakdown: dict[str, float] | None = None


class LLMJudge:
    """兼容旧接口的裁判：内部走多维 Grader + 加权奖励."""

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm
        self.mode = settings.resolved_eval_judge_mode()
        self.pipeline = GradingPipeline(llm)

    async def score(
        self,
        *,
        query: str,
        answer: str,
        tool_trace: list[dict[str, Any]],
        rubric: str = "",
        context: str = "advisory",
        expectations: dict[str, Any] | None = None,
        reference_response: str = "",
    ) -> JudgeScore:
        if not settings.eval_judge_enabled:
            return JudgeScore(score=5.0, passed=True, reason="裁判已关闭", mode="disabled")

        exp = dict(expectations or {})
        if rubric:
            exp.setdefault("judge_rubric", rubric)

        result = await self.pipeline.grade(
            query=query,
            answer=answer,
            tool_trace=tool_trace,
            context=context,
            expectations=exp,
            reference_response=reference_response,
        )
        return self._from_pipeline(result)

    @staticmethod
    def _from_pipeline(result: PipelineGradeResult) -> JudgeScore:
        return JudgeScore(
            score=result.reward_score,
            passed=result.passed,
            reason=result.reason,
            mode=result.mode,
            grader_scores=result.grader_scores,
            reward_breakdown=result.reward_breakdown,
        )
