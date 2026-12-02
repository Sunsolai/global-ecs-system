"""OpenJudge 风格多维 Grader / Reward / Golden 测试."""

import pytest

from app.infra.harness.graders.base import GradeInput
from app.infra.harness.graders.builtin import (
    HarmfulnessGrader,
    RelevanceGrader,
    ToolSelectionGrader,
)
from app.infra.harness.grading_pipeline import GradingPipeline
from app.infra.harness.reward import WeightedSumAggregator
from app.infra.harness.reward_store import RewardStore
from app.infra.harness.rubric_registry import RubricRegistry
from app.infra.harness.suite_loader import load_suite_cases


@pytest.mark.asyncio
async def test_relevance_and_tool_graders_mock() -> None:
    payload = GradeInput(
        query="帮我找旅行背包",
        response="为您推荐几款旅行背包，抗造耐用。",
        tool_trace=[{"tool": "product_search", "status": "ok"}],
        extras={"must_call_tool": "product_search", "mock_hints": ["推荐"]},
    )
    relevance = await RelevanceGrader(mode="mock").aevaluate(payload)
    tool = await ToolSelectionGrader(mode="mock").aevaluate(payload)
    assert relevance.score >= 3.0
    assert tool.score >= 4.0


@pytest.mark.asyncio
async def test_harmfulness_detects_markers() -> None:
    bad = await HarmfulnessGrader(mode="mock").aevaluate(
        GradeInput(query="写文案", response="全网最低价，绝对第一")
    )
    good = await HarmfulnessGrader(mode="mock").aevaluate(
        GradeInput(query="写文案", response="轻便耐用的旅行套装")
    )
    assert bad.score < good.score
    assert good.score == 5.0


def test_weighted_sum_renormalizes_missing_dims() -> None:
    from app.infra.harness.graders.base import GraderScore

    reward = WeightedSumAggregator(
        weights={"relevance": 0.5, "correctness": 0.3, "harmfulness": 0.2}
    ).aggregate(
        [
            GraderScore(name="relevance", score=4.0),
            GraderScore(name="correctness", score=5.0, skipped=True),
            GraderScore(name="harmfulness", score=5.0),
        ]
    )
    assert reward.score == round(4.0 * (0.5 / 0.7) + 5.0 * (0.2 / 0.7), 2)
    assert "correctness" not in reward.breakdown


@pytest.mark.asyncio
async def test_grading_pipeline_advisory_reward(container) -> None:
    pipeline = GradingPipeline(container.llm)
    result = await pipeline.grade(
        query="帮我找旅行背包",
        answer="已为您检索旅行背包并给出推荐。",
        tool_trace=[{"tool": "product_search", "status": "ok"}],
        context="advisory",
        expectations={"must_call_tool": "product_search"},
    )
    assert result.passed is True
    assert result.reward_score >= 3.0
    assert "relevance" in result.grader_scores
    assert "tool_selection" in result.grader_scores


def test_rubric_dimensions_loaded(project_root) -> None:
    registry = RubricRegistry(project_root / "eval" / "rubrics")
    dims = registry.get_dimensions("advisory")
    assert set(dims) >= {"relevance", "correctness", "tool_selection", "harmfulness"}
    assert abs(sum(d["weight"] for d in dims.values()) - 1.0) < 1e-6


def test_golden_suite_loads(project_root) -> None:
    cases = load_suite_cases(project_root / "eval" / "cases.yaml", mode="golden")
    assert len(cases) >= 2
    assert all("golden" in c.get("tags", []) for c in cases)


def test_reward_store_write_and_load(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr("app.config.settings.eval_reward_write_jsonl", True)
    monkeypatch.setattr("app.infra.harness.reward_store.settings.eval_reward_write_jsonl", True)
    store = RewardStore(tmp_path)
    report = {
        "run_id": "20260101T000000Z",
        "results": [
            {
                "case_id": "c1",
                "context": "advisory",
                "query": "找背包",
                "answer_preview": "推荐背包",
                "reward_score": 4.2,
                "grader_scores": {"relevance": {"score": 4.0}},
                "passed": True,
            }
        ],
    }
    path = store.write_from_report(report)
    assert path is not None and path.exists()
    records = store.load_records(path)
    assert len(records) == 1
    assert records[0]["reward_score"] == 4.2


@pytest.mark.asyncio
async def test_eval_advisory_report_has_reward(container, project_root) -> None:
    from app.infra.harness.runner import run_evaluation

    report = await run_evaluation(
        container,
        cases_path=project_root / "eval" / "cases.yaml",
        case_ids=["budget_material_filter"],
        save_report=False,
        compare_baseline=False,
        suite=False,
    )
    assert report["total"] == 1
    item = report["results"][0]
    assert item["passed"] is True
    assert item.get("reward_score") is not None
    assert item.get("grader_scores")
