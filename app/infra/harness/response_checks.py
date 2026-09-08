"""Harness 响应断言 - 用于非 advisory 上下文的 JSON 检查."""

from typing import Any





def check_response_expectations(

    *,

    status_code: int,

    body: dict[str, Any],

    expectations: dict[str, Any],

) -> dict[str, bool]:

    """根据 expectations 校验 HTTP 响应."""

    checks: dict[str, bool] = {}

    exp_status = expectations.get("status_code", 200)

    checks["status_code"] = status_code == exp_status

    json_exp = expectations.get("json", {})

    if "must_have" in json_exp:

        checks["must_have_fields"] = all(field in body for field in json_exp["must_have"])

    if "equals" in json_exp:

        for key, expected in json_exp["equals"].items():

            checks[f"equals.{key}"] = body.get(key) == expected

    if "min" in json_exp:

        for key, minimum in json_exp["min"].items():

            value = body.get(key)

            if isinstance(value, list):

                checks[f"min.{key}"] = len(value) >= minimum

            elif isinstance(value, (int, float)):

                checks[f"min.{key}"] = value >= minimum

            else:

                checks[f"min.{key}"] = False

    if "must_contain_text" in json_exp:

        text = str(body)

        checks["must_contain_text"] = all(token in text for token in json_exp["must_contain_text"])

    return checks
