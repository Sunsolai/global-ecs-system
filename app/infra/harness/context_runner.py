"""Harness 多上下文用例执行 - 通过 ASGI 调用各限界上下文 API."""

from __future__ import annotations

from dataclasses import dataclass, field

from typing import Any





@dataclass

class ContextEvalOutcome:

    """非 advisory 上下文评测执行结果."""

    status_code: int

    body: dict[str, Any] = field(default_factory=dict)

    answer: str = ""

    tool_trace: list[dict[str, Any]] = field(default_factory=list)

    product_cards: list[dict[str, Any]] = field(default_factory=list)

    error: str = ""





def _substitute(value: Any, variables: dict[str, Any]) -> Any:

    """递归替换路径/JSON 中的 {变量}."""

    if isinstance(value, str):

        try:

            return value.format(**variables)

        except KeyError:

            return value

    if isinstance(value, dict):

        return {key: _substitute(item, variables) for key, item in value.items()}

    if isinstance(value, list):

        return [_substitute(item, variables) for item in value]

    return value





class ContextCaseRunner:

    """通过 httpx ASGI 客户端执行多步 API 用例."""

    def __init__(self, container: Any | None = None) -> None:

        self.container = container

    async def run(self, case: dict[str, Any]) -> ContextEvalOutcome:

        from httpx import ASGITransport, AsyncClient

        from app.composition import set_container

        from app.presentation.asgi import app

        if self.container is not None:

            set_container(self.container)

        variables: dict[str, Any] = {}

        last_status = 0

        last_body: dict[str, Any] = {}

        steps = case.get("steps")

        if not steps:

            steps = [

                {

                    "method": case.get("method", "POST"),

                    "path": case["path"],

                    "json": case.get("json"),

                }

            ]

        try:

            transport = ASGITransport(app=app)

            async with AsyncClient(transport=transport, base_url="http://testserver") as client:

                for step in steps:

                    method = str(step.get("method", "POST")).upper()

                    path = _substitute(step["path"], variables)

                    json_body = step.get("json")

                    if json_body is not None:

                        json_body = _substitute(json_body, variables)

                    if method == "GET":

                        response = await client.get(path)

                    elif method == "POST":

                        response = await client.post(path, json=json_body)

                    elif method == "DELETE":

                        response = await client.delete(path)

                    else:

                        raise ValueError(f"不支持的 HTTP 方法: {method}")

                    last_status = response.status_code

                    if response.headers.get("content-type", "").startswith("application/json"):
                        payload = response.json()
                        last_body = payload if isinstance(payload, dict) else {"items": payload}
                    else:

                        last_body = {"raw": response.text[:500]}

                    extract = step.get("extract") or {}

                    for var_name, field_name in extract.items():

                        variables[var_name] = last_body.get(field_name)

            preview = str(last_body)[:300]

            return ContextEvalOutcome(

                status_code=last_status,

                body=last_body,

                answer=preview,

            )

        except Exception as exc:

            return ContextEvalOutcome(status_code=0, error=str(exc), answer=str(exc)[:300])
