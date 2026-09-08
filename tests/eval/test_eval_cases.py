"""Harness 评测用例 pytest 化 — 对应 eval/cases.yaml 五条用例."""

from pathlib import Path

import pytest

from app.infra.harness.runner import run_evaluation





@pytest.mark.asyncio

async def test_eval_all_cases_pass(container, project_root) -> None:

    cases_path = project_root / "eval" / "cases.yaml"

    report = await run_evaluation(

        container,

        cases_path=cases_path,

        save_report=False,

        compare_baseline=False,

        suite=False,

    )

    assert report["total"] == 7

    assert report["passed"] == 7

    assert report["pass_rate"] == 100.0

    for item in report["results"]:

        assert item["passed"] is True, f"case {item['case_id']} failed: {item}"





@pytest.mark.asyncio

async def test_eval_budget_material_filter(container, project_root) -> None:

    cases_path = project_root / "eval" / "cases.yaml"

    report = await run_evaluation(

        container,

        cases_path=cases_path,

        case_ids=["budget_material_filter"],

        save_report=False,

        compare_baseline=False,

        suite=False,

    )

    assert report["passed"] == 1

    result = report["results"][0]

    assert result["checks"].get("must_call_tool") is True

    assert result["checks"].get("must_not_contain") is True
