"""Harness 全套件评测 - advisory + 7 个上下文."""

from pathlib import Path

import pytest

from app.infra.harness.runner import run_evaluation





@pytest.mark.asyncio

async def test_eval_full_suite_pass(container, project_root) -> None:

    report = await run_evaluation(

        container,

        cases_path=project_root / "eval" / "cases.yaml",

        save_report=False,

        compare_baseline=False,

        suite=True,

    )

    assert report["total"] == 23

    assert report["passed"] == 23

    assert report["pass_rate"] == 100.0

    by_context = report.get("by_context") or {}

    for ctx in ("advisory", "creative", "assessment", "sdd", "videoclip", "dataplatform", "knowledge", "finetune"):

        assert ctx in by_context

        assert by_context[ctx]["pass_rate"] == 100.0

    for item in report["results"]:

        assert item["passed"] is True, f"{item['context']}/{item['case_id']} failed: {item}"





@pytest.mark.asyncio

async def test_eval_creative_context_only(container, project_root) -> None:

    report = await run_evaluation(

        container,

        cases_path=project_root / "eval" / "cases.yaml",

        case_ids=["creative_generate", "creative_compliance"],

        save_report=False,

        compare_baseline=False,

        suite=True,

    )

    assert report["total"] == 2

    assert report["passed"] == 2
