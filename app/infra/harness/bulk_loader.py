"""Harness 批量用例 JSONL 导入."""

import json
from pathlib import Path
from typing import Any

from app.infra.harness.schema import validate_cases


def load_bulk_cases(
    path: Path,
    *,
    default_context: str = "advisory",
    max_cases: int = 1000,
    source_label: str | None = None,
) -> list[dict[str, Any]]:
    """从 JSONL 文件导入评测用例，每行一个 JSON 对象."""
    if not path.is_file():
        return []

    cases: list[dict[str, Any]] = []
    label = source_label or str(path)
    with path.open(encoding="utf-8") as handle:
        for index, line in enumerate(handle):
            if len(cases) >= max_cases:
                break
            text = line.strip()
            if not text:
                continue
            item = json.loads(text)
            case = dict(item)
            case.setdefault("context", default_context)
            case.setdefault("tags", ["bulk"])
            cases.append(case)

    return validate_cases(cases, source=label)


def load_bulk_dir(
    directory: Path,
    *,
    max_cases: int = 1000,
) -> list[dict[str, Any]]:
    """加载目录下全部 .jsonl 批量用例."""
    if not directory.is_dir():
        return []
    merged: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.jsonl")):
        remaining = max_cases - len(merged)
        if remaining <= 0:
            break
        merged.extend(
            load_bulk_cases(
                path,
                default_context=path.stem,
                max_cases=remaining,
                source_label=str(path),
            )
        )
    return merged
