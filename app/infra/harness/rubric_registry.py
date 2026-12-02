"""Harness 分上下文 Rubric 注册表."""

from pathlib import Path
from typing import Any

import yaml

from app.infra.harness.reward import DEFAULT_DIMENSION_WEIGHTS

DEFAULT_WEIGHTS = {
    "answer_length": 0.3,
    "query_overlap": 0.5,
    "tool_success": 0.2,
}


class RubricRegistry:
    """从 eval/rubrics/{context}.yaml 加载默认 rubric、legacy weights 与 dimensions."""

    def __init__(self, rubrics_dir: Path | None = None) -> None:
        root = rubrics_dir or Path(__file__).resolve().parents[3] / "eval" / "rubrics"
        self.rubrics_dir = root
        self._cache: dict[str, dict[str, Any]] = {}

    def _load(self, context: str) -> dict[str, Any]:
        if context in self._cache:
            return self._cache[context]
        path = self.rubrics_dir / f"{context}.yaml"
        if not path.is_file():
            payload = {
                "context": context,
                "weights": dict(DEFAULT_WEIGHTS),
                "default_rubric": "",
                "dimensions": {
                    name: {"weight": weight} for name, weight in DEFAULT_DIMENSION_WEIGHTS.items()
                },
                "mock_hints": [],
                "enforce_on_contract": False,
            }
            self._cache[context] = payload
            return payload
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        data.setdefault("context", context)
        data.setdefault("weights", dict(DEFAULT_WEIGHTS))
        data.setdefault("default_rubric", "")
        data.setdefault("mock_hints", [])
        data.setdefault("enforce_on_contract", False)
        if not data.get("dimensions"):
            data["dimensions"] = {
                name: {"weight": weight} for name, weight in DEFAULT_DIMENSION_WEIGHTS.items()
            }
        self._cache[context] = data
        return data

    def get_rubric(self, context: str, override: str = "") -> str:
        if override:
            return override
        return str(self._load(context).get("default_rubric", ""))

    def get_weights(self, context: str) -> dict[str, float]:
        weights = self._load(context).get("weights", DEFAULT_WEIGHTS)
        return {str(k): float(v) for k, v in weights.items()}

    def get_dimensions(self, context: str) -> dict[str, dict[str, Any]]:
        dims = self._load(context).get("dimensions") or {}
        normalized: dict[str, dict[str, Any]] = {}
        for name, cfg in dims.items():
            if isinstance(cfg, dict):
                normalized[str(name)] = {
                    "weight": float(cfg.get("weight", 1.0)),
                    **{k: v for k, v in cfg.items() if k != "weight"},
                }
            else:
                normalized[str(name)] = {"weight": float(cfg)}
        return normalized

    def get_mock_hints(self, context: str) -> list[str]:
        hints = self._load(context).get("mock_hints", [])
        return [str(item) for item in hints]

    def enforce_on_contract(self, context: str) -> bool:
        return bool(self._load(context).get("enforce_on_contract", False))

    def resolve(self, context: str, case_expectations: dict[str, Any] | None = None) -> dict[str, Any]:
        exp = case_expectations or {}
        return {
            "context": context,
            "rubric": self.get_rubric(context, str(exp.get("judge_rubric", ""))),
            "weights": self.get_weights(context),
            "dimensions": self.get_dimensions(context),
            "mock_hints": self.get_mock_hints(context),
            "enforce_on_contract": self.enforce_on_contract(context),
        }


_registry: RubricRegistry | None = None


def get_rubric_registry() -> RubricRegistry:
    global _registry
    if _registry is None:
        _registry = RubricRegistry()
    return _registry


def reset_rubric_registry() -> None:
    global _registry
    _registry = None
