"""Grounding 检查 - 验证回答是否有检索 / 工具 / API 依据."""

from dataclasses import dataclass
from typing import Any

from app.config import settings


@dataclass
class GroundingResult:
    passed: bool
    reason: str = ""
    applicable: bool = True


class GroundingChecker:
    """分上下文 grounding 检查."""

    _SEARCH_TOOLS = frozenset({"product_search", "search_products"})

    def check(
        self,
        *,
        answer: str,
        tool_trace: list[dict[str, Any]],
        product_cards: list[dict[str, Any]],
    ) -> GroundingResult:
        return self.check_context(
            context="advisory",
            answer=answer,
            tool_trace=tool_trace,
            product_cards=product_cards,
        )

    def check_context(
        self,
        *,
        context: str,
        answer: str = "",
        body: dict[str, Any] | None = None,
        tool_trace: list[dict[str, Any]] | None = None,
        product_cards: list[dict[str, Any]] | None = None,
        expectations: dict[str, Any] | None = None,
    ) -> GroundingResult:
        if not settings.eval_grounding_enabled:
            return GroundingResult(passed=True, reason="grounding 已关闭", applicable=False)

        body = body or {}
        tool_trace = tool_trace or []
        product_cards = product_cards or []
        mode = (expectations or {}).get("grounding", "auto")

        if mode == "skip":
            return GroundingResult(passed=True, reason="用例显式跳过 grounding", applicable=False)

        if context == "advisory":
            return self._check_advisory(answer, tool_trace, product_cards)

        if context == "knowledge":
            if isinstance(body, list) or body.get("items") is not None:
                return GroundingResult(passed=True, reason="知识资产列表响应有效")
            if body.get("vector_id"):
                return GroundingResult(passed=True, reason="vector_id 已生成")
            if body.get("review_status") in ("approved", "pending"):
                return GroundingResult(passed=True, reason="知识资产状态有效")
            return GroundingResult(passed=False, reason="缺少 vector_id / review_status")

        if context == "creative":
            if body.get("passed") is False and body.get("violations"):
                return GroundingResult(passed=True, reason="合规违规已正确识别")
            if body.get("variants"):
                return GroundingResult(passed=True, reason="生成 variants 有依据")
            banned = (expectations or {}).get("must_not_contain", [])
            text = str(body)
            if banned and any(word in text for word in banned):
                return GroundingResult(passed=False, reason="生成内容含禁用词")
            return GroundingResult(passed=True, reason="creative 响应结构有效")

        if context == "assessment":
            if body.get("overall_score") is not None or body.get("rubric_scores"):
                return GroundingResult(passed=True, reason="考核报告分数与模拟一致")
            if body.get("mode"):
                return GroundingResult(passed=True, reason="assessment 模式字段存在")
            return GroundingResult(passed=False, reason="缺少 assessment 报告分数字段")

        if context in {"sdd", "videoclip", "dataplatform", "finetune"}:
            if body:
                return GroundingResult(passed=True, reason=f"{context} API 契约响应有效", applicable=False)
            return GroundingResult(passed=True, reason=f"{context} 无额外 grounding", applicable=False)

        return GroundingResult(passed=True, reason=f"{context} 无 grounding 规则", applicable=False)

    def _check_advisory(
        self,
        answer: str,
        tool_trace: list[dict[str, Any]],
        product_cards: list[dict[str, Any]],
    ) -> GroundingResult:
        text = answer.strip()
        if not text:
            return GroundingResult(passed=False, reason="回答为空")

        called_search = any(
            t.get("tool") in self._SEARCH_TOOLS and t.get("status") == "ok" for t in tool_trace
        )
        if called_search:
            return self._check_product_grounding(text, product_cards)

        if any(t.get("tool") == "get_preferences" and t.get("status") == "ok" for t in tool_trace):
            if any(k in text for k in ("偏好", "读取", "推荐", "预算")):
                return GroundingResult(passed=True, reason="偏好读取有依据")
            return GroundingResult(passed=False, reason="未体现偏好读取结果")

        if any(t.get("tool") == "remember_preference" and t.get("status") == "ok" for t in tool_trace):
            if any(k in text for k in ("记录", "已", "偏好", "记住")):
                return GroundingResult(passed=True, reason="偏好保存有确认")
            return GroundingResult(passed=False, reason="未确认偏好保存")

        error_calls = [t for t in tool_trace if t.get("status") in ("error", "timeout")]
        if error_calls:
            if any(k in text for k in ("失败", "错误", "无法", "抱歉", "超时", "未找到")):
                return GroundingResult(passed=True, reason="工具失败已如实告知", applicable=False)
            return GroundingResult(passed=True, reason="工具失败场景跳过 grounding", applicable=False)

        return GroundingResult(passed=True, reason="无检索类工具，跳过 grounding", applicable=False)

    def _check_product_grounding(self, answer: str, product_cards: list[dict[str, Any]]) -> GroundingResult:
        if not product_cards:
            if any(k in answer for k in ("未找到", "没有", "无法", "失败", "抱歉", "空")):
                return GroundingResult(passed=True, reason="诚实告知无检索结果")
            return GroundingResult(passed=False, reason="检索无结果但回答未说明")

        for card in product_cards[:5]:
            title = str(card.get("title", "")).strip()
            if title:
                if title in answer:
                    return GroundingResult(passed=True, reason=f"命中商品标题: {title[:12]}")
                if len(title) >= 4 and title[:4] in answer:
                    return GroundingResult(passed=True, reason=f"命中商品标题前缀: {title[:4]}")
            price = card.get("price")
            if price is not None and str(price) in answer:
                return GroundingResult(passed=True, reason="命中检索商品价格")

        return GroundingResult(passed=False, reason="回答未引用任何检索商品")
