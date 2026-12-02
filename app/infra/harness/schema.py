"""Harness 用例 Schema 校验与套件过滤."""

from typing import Any

VALID_CONTEXTS = frozenset(
    {
        "advisory",
        "creative",
        "assessment",
        "sdd",
        "videoclip",
        "dataplatform",
        "knowledge",
        "finetune",
    }
)

VALID_SEVERITIES = frozenset({"blocker", "major", "minor"})
VALID_SUITE_MODES = frozenset({"smoke", "full", "industry", "golden"})


class EvalCaseValidationError(ValueError):
    """用例 Schema 校验失败."""


def validate_case(case: dict[str, Any], *, source: str = "") -> dict[str, Any]:
    """校验并规范化单条评测用例."""
    if not isinstance(case, dict):
        raise EvalCaseValidationError(f"{source}: 用例必须是对象")

    case_id = case.get("id")
    if not case_id or not isinstance(case_id, str):
        raise EvalCaseValidationError(f"{source}: 缺少 string 类型 id")

    context = case.get("context", "advisory")
    if context not in VALID_CONTEXTS:
        raise EvalCaseValidationError(f"{source}: 未知 context={context}")

    normalized = dict(case)
    normalized["context"] = context
    normalized.setdefault("tags", ["smoke"])
    normalized.setdefault("severity", "blocker")

    tags = normalized["tags"]
    if not isinstance(tags, list) or not all(isinstance(t, str) for t in tags):
        raise EvalCaseValidationError(f"{source}: tags 必须为字符串列表")

    severity = normalized["severity"]
    if severity not in VALID_SEVERITIES:
        raise EvalCaseValidationError(f"{source}: severity 必须为 blocker|major|minor")

    if context == "advisory":
        has_query = bool(case.get("query"))
        has_api = bool(case.get("path") or case.get("steps"))
        if not has_query and not has_api:
            raise EvalCaseValidationError(f"{source}: advisory 用例需要 query 或 path/steps")
    else:
        has_path = bool(case.get("path"))
        has_steps = bool(case.get("steps"))
        if not has_path and not has_steps:
            raise EvalCaseValidationError(f"{source}: 非 advisory 用例需要 path 或 steps")

    return normalized


def validate_cases(cases: list[dict[str, Any]], *, source: str = "") -> list[dict[str, Any]]:
    """批量校验用例，重复 id 直接 fail-fast."""
    seen: set[str] = set()
    validated: list[dict[str, Any]] = []
    for index, case in enumerate(cases):
        item = validate_case(case, source=f"{source}[{index}]")
        if item["id"] in seen:
            raise EvalCaseValidationError(f"{source}: 重复 case id={item['id']}")
        seen.add(item["id"])
        validated.append(item)
    return validated


def filter_by_suite_mode(cases: list[dict[str, Any]], mode: str) -> list[dict[str, Any]]:
    """按 smoke / full / industry / golden 过滤用例集."""
    if mode not in VALID_SUITE_MODES:
        raise EvalCaseValidationError(f"未知 suite 模式: {mode}")

    if mode == "full":
        return [c for c in cases if "golden" not in c.get("tags", [])]

    if mode == "smoke":
        return [c for c in cases if "smoke" in c.get("tags", [])]

    if mode == "industry":
        return [
            c for c in cases
            if "industry" in c.get("tags", []) or "smoke" in c.get("tags", [])
        ]

    if mode == "golden":
        return [c for c in cases if "golden" in c.get("tags", [])]

    return list(cases)
