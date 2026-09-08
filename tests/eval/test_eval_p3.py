"""P3 Harness 门禁、Rubric 与 bulk 导入测试."""

import pytest

from app.infra.harness.bulk_loader import load_bulk_cases
from app.infra.harness.eval_gate import apply_finetune_eval_gate
from app.infra.harness.grounding import GroundingChecker
from app.infra.harness.rubric_registry import RubricRegistry
from app.contexts.finetune.domain.job import FinetuneJob, JobStatus


def test_rubric_registry_loads_advisory(project_root) -> None:
    registry = RubricRegistry(project_root / "eval" / "rubrics")
    rubric = registry.get_rubric("advisory")
    assert "咨询" in rubric or rubric
    weights = registry.get_weights("advisory")
    assert sum(weights.values()) > 0


def test_grounding_knowledge_vector_id() -> None:
    checker = GroundingChecker()
    result = checker.check_context(
        context="knowledge",
        body={"vector_id": "vec_abc", "review_status": "approved"},
    )
    assert result.passed is True


def test_grounding_creative_variants() -> None:
    checker = GroundingChecker()
    result = checker.check_context(
        context="creative",
        body={"variants": [{"text": "hello"}], "mode": "mock"},
    )
    assert result.passed is True


def test_bulk_loader_jsonl(project_root, tmp_path) -> None:
    path = tmp_path / "sample.jsonl"
    path.write_text(
        '{"id": "bulk_case_1", "context": "advisory", "query": "测试", "expectations": {"must_contain": ["测试"]}}\n',
        encoding="utf-8",
    )
    cases = load_bulk_cases(path, default_context="advisory")
    assert len(cases) == 1
    assert cases[0]["id"] == "bulk_case_1"


@pytest.mark.asyncio
async def test_finetune_eval_gate_passes(container, monkeypatch) -> None:
    monkeypatch.setattr("app.config.settings.eval_gate_enabled", True)
    monkeypatch.setattr("app.infra.harness.eval_gate.settings.eval_gate_enabled", True)

    async def _fake_run_evaluation(*_args, **_kwargs):
        return {
            "run_id": "20260101T000000Z",
            "pass_rate": 100.0,
            "total": 14,
            "passed": 14,
            "by_context": {"advisory": {"pass_rate": 100.0}},
            "regression": {"regressed": False},
        }

    monkeypatch.setattr("app.infra.harness.eval_gate.run_evaluation", _fake_run_evaluation)

    job = FinetuneJob(id="job-gate-test", dataset_id="ds1", base_model="qwen2.5-7b", lora_rank=8)
    job.mark_completed({"loss": 0.1}, {"pending_harness_gate": True})
    updated = await apply_finetune_eval_gate(container, job)
    assert updated.ab_compare is not None
    assert updated.ab_compare.get("harness_run_id") == "20260101T000000Z"
    assert updated.ab_compare.get("gate_passed") is True
    assert updated.status == JobStatus.COMPLETED
