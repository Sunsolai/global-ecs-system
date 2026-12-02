"""OpenJudge 风格加权奖励聚合."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.infra.harness.graders.base import GraderScore


DEFAULT_DIMENSION_WEIGHTS: dict[str, float] = {
    "relevance": 0.30,
    "correctness": 0.30,
    "tool_selection": 0.25,
    "harmfulness": 0.15,
}


@dataclass
class RewardResult:
    """聚合后的训练/观测奖励信号（1-5）."""

    score: float
    breakdown: dict[str, float] = field(default_factory=dict)
    weights_used: dict[str, float] = field(default_factory=dict)
    reason: str = ""


class WeightedSumAggregator:
    """对未跳过的 grader 分数做加权求和；缺维时重归一化权重."""

    def __init__(self, weights: dict[str, float] | None = None, name: str = "training_reward") -> None:
        self.name = name
        self.weights = dict(weights or DEFAULT_DIMENSION_WEIGHTS)

    def aggregate(self, scores: list[GraderScore]) -> RewardResult:
        active = [s for s in scores if not s.skipped]
        if not active:
            return RewardResult(score=0.0, reason="无可用 grader 分数")

        raw_weights: dict[str, float] = {}
        for item in active:
            raw_weights[item.name] = float(self.weights.get(item.name, 1.0))
        total_w = sum(raw_weights.values())
        if total_w <= 0:
            equal = 1.0 / len(active)
            normalized = {item.name: equal for item in active}
        else:
            normalized = {k: v / total_w for k, v in raw_weights.items()}

        breakdown = {item.name: item.score for item in active}
        reward = sum(breakdown[name] * normalized[name] for name in breakdown)
        parts = [f"{name}={breakdown[name]:.2f}*{normalized[name]:.2f}" for name in breakdown]
        return RewardResult(
            score=round(reward, 2),
            breakdown=breakdown,
            weights_used=normalized,
            reason="; ".join(parts),
        )


def scores_to_dict(scores: list[GraderScore]) -> dict[str, Any]:
    return {
        item.name: {
            "score": item.score,
            "reason": item.reason,
            "mode": item.mode,
            "skipped": item.skipped,
        }
        for item in scores
    }
