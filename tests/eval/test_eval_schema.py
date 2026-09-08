"""Harness suite 模式与 schema 校验."""

import pytest

from app.infra.harness.schema import filter_by_suite_mode, validate_case
from app.infra.harness.suite_loader import load_suite_cases


def test_validate_case_requires_id() -> None:
    with pytest.raises(Exception):
        validate_case({"context": "advisory", "query": "hello"})


def test_smoke_suite_filters_regression(project_root) -> None:
    cases = load_suite_cases(project_root / "eval" / "cases.yaml", mode="smoke")
    assert all("smoke" in c.get("tags", []) for c in cases)
    assert len(cases) == 14


def test_industry_suite_includes_travel_gear(project_root) -> None:
    cases = load_suite_cases(project_root / "eval" / "cases.yaml", mode="industry")
    ids = {c["id"] for c in cases}
    assert "travel_gear_backpack_search" in ids
    assert "creative_generate" in ids
