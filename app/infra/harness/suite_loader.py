"""Harness 多上下文用例加载."""

from pathlib import Path

from typing import Any

import yaml

from app.config import settings

from app.infra.harness.bulk_loader import load_bulk_dir

from app.infra.harness.schema import filter_by_suite_mode, validate_cases


def default_contexts_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "eval" / "contexts"


def _load_yaml_cases(path: Path, default_context: str) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    cases: list[dict[str, Any]] = []
    for item in data.get("cases", []):
        case = dict(item)
        case.setdefault("context", default_context)
        cases.append(case)
    return validate_cases(cases, source=str(path))


def load_context_cases(contexts_dir: Path | None = None) -> list[dict[str, Any]]:
    """加载 eval/contexts/*.yaml 中全部用例."""
    root = contexts_dir or default_contexts_dir()
    cases: list[dict[str, Any]] = []
    if not root.is_dir():
        return cases
    for path in sorted(root.glob("*.yaml")):
        cases.extend(_load_yaml_cases(path, path.stem))
    return cases


def load_industry_context_cases(industry_id: str | None = None) -> list[dict[str, Any]]:
    """加载 industries/{id}/eval/contexts/*.yaml 行业扩展用例."""
    industry = industry_id or settings.industry_id
    root = settings.industry_dir / industry / "eval" / "contexts"
    if not root.is_dir():
        return []
    cases: list[dict[str, Any]] = []
    for path in sorted(root.glob("*.yaml")):
        tagged = _load_yaml_cases(path, path.stem)
        for case in tagged:
            case.setdefault("tags", [])
            if "industry" not in case["tags"]:
                case["tags"] = [*case["tags"], "industry"]
        cases.extend(tagged)
    return cases


def load_advisory_cases(cases_path: Path) -> list[dict[str, Any]]:
    """加载 advisory 用例并标记 context."""
    return _load_yaml_cases(cases_path, "advisory")


def default_golden_dir() -> Path:
    return Path(__file__).resolve().parents[3] / "eval" / "golden"


def load_golden_cases(golden_dir: Path | None = None) -> list[dict[str, Any]]:
    """加载 eval/golden/*.yaml 校准用例."""
    root = golden_dir or default_golden_dir()
    cases: list[dict[str, Any]] = []
    if not root.is_dir():
        return cases
    for path in sorted(root.glob("*.yaml")):
        loaded = _load_yaml_cases(path, path.stem)
        for case in loaded:
            case.setdefault("tags", [])
            if "golden" not in case["tags"]:
                case["tags"] = [*case["tags"], "golden"]
        cases.extend(loaded)
    return cases


def load_suite_cases(
    advisory_path: Path | None = None,
    *,
    mode: str | None = None,
) -> list[dict[str, Any]]:
    """合并 advisory + 7 上下文 (+ 可选行业扩展 / golden) 并按 suite 模式过滤."""
    from app.infra.harness.runner import default_cases_path

    path = advisory_path or default_cases_path()
    suite_mode = mode or settings.eval_suite
    merged: list[dict[str, Any]] = []

    if suite_mode == "golden":
        merged.extend(load_golden_cases())
        return filter_by_suite_mode(merged, suite_mode)

    merged.extend(load_advisory_cases(path))
    merged.extend(load_context_cases())

    if suite_mode == "industry":
        merged.extend(load_industry_context_cases())

    if settings.eval_bulk_enabled:
        bulk_dir = Path(__file__).resolve().parents[3] / "eval" / "bulk"
        merged.extend(load_bulk_dir(bulk_dir, max_cases=settings.eval_bulk_max_cases))

    return filter_by_suite_mode(merged, suite_mode)
