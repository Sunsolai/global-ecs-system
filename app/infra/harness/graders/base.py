"""OpenJudge 风格 Grader 基类与评分结果."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class GraderScore:
    """单维评分结果，分数统一为 1-5."""

    name: str
    score: float
    reason: str = ""
    mode: str = "mock"
    skipped: bool = False


@dataclass
class GradeInput:
    """Grader 统一入参（字段可按 mapper 从 case 映射）."""

    query: str = ""
    response: str = ""
    reference_response: str = ""
    tool_trace: list[dict[str, Any]] = field(default_factory=list)
    context: str = "advisory"
    rubric: str = ""
    extras: dict[str, Any] = field(default_factory=dict)


class BaseGrader(ABC):
    """可复用的单维评分器."""

    name: str = "base"

    @abstractmethod
    async def aevaluate(self, payload: GradeInput) -> GraderScore:
        """对单条样本打分."""


def clamp_score(score: float, low: float = 1.0, high: float = 5.0) -> float:
    return round(min(high, max(low, score)), 2)
