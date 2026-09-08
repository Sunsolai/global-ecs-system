"""Grounding 检查 - 验证回答是否有检索 / 工具依据."""





from dataclasses import dataclass  # 导入数据类

from typing import Any  # 导入类型注解





from app.config import settings  # 导入全局配置





# Grounding 检查结果

@dataclass

class GroundingResult:

    passed: bool  # 是否通过

    reason: str = ""  # 说明

    applicable: bool = True  # 是否适用（不适用时视为通过）





# 检查 Agent 回答是否 grounded 于工具输出或检索结果

class GroundingChecker:

    # 商品检索类工具名集合

    _SEARCH_TOOLS = frozenset({"product_search", "search_products"})



    # 执行 grounding 检查

    def check(

        self,

        *,

        answer: str,

        tool_trace: list[dict[str, Any]],

        product_cards: list[dict[str, Any]],

    ) -> GroundingResult:

        if not settings.eval_grounding_enabled:  # 未启用时跳过

            return GroundingResult(passed=True, reason="grounding 已关闭", applicable=False)



        text = answer.strip()  # 回答文本

        if not text:  # 空回答不通过

            return GroundingResult(passed=False, reason="回答为空")



        called_search = any(

            t.get("tool") in self._SEARCH_TOOLS and t.get("status") == "ok" for t in tool_trace

        )  # 是否成功调用商品检索



        if called_search:  # 检索类 grounding

            return self._check_product_grounding(text, product_cards)



        if any(t.get("tool") == "get_preferences" and t.get("status") == "ok" for t in tool_trace):  # 读偏好

            if any(k in text for k in ("偏好", "读取", "推荐", "预算")):

                return GroundingResult(passed=True, reason="偏好读取有依据")

            return GroundingResult(passed=False, reason="未体现偏好读取结果")



        if any(t.get("tool") == "remember_preference" and t.get("status") == "ok" for t in tool_trace):  # 写偏好

            if any(k in text for k in ("记录", "已", "偏好", "记住")):

                return GroundingResult(passed=True, reason="偏好保存有确认")

            return GroundingResult(passed=False, reason="未确认偏好保存")



        error_calls = [t for t in tool_trace if t.get("status") in ("error", "timeout")]  # 工具失败

        if error_calls:  # 失败场景不要求引用检索，但回答应诚实

            if any(k in text for k in ("失败", "错误", "无法", "抱歉", "超时", "未找到")):

                return GroundingResult(passed=True, reason="工具失败已如实告知", applicable=False)

            return GroundingResult(passed=True, reason="工具失败场景跳过 grounding", applicable=False)



        return GroundingResult(passed=True, reason="无检索类工具，跳过 grounding", applicable=False)  # 默认不适用



    # 检查回答是否引用 product_cards 中的检索结果

    def _check_product_grounding(self, answer: str, product_cards: list[dict[str, Any]]) -> GroundingResult:

        if not product_cards:  # 检索无结果

            if any(k in answer for k in ("未找到", "没有", "无法", "失败", "抱歉", "空")):

                return GroundingResult(passed=True, reason="诚实告知无检索结果")

            return GroundingResult(passed=False, reason="检索无结果但回答未说明")



        for card in product_cards[:5]:  # 抽查前 5 张卡片

            title = str(card.get("title", "")).strip()  # 商品标题

            if title:

                if title in answer:  # 完整标题命中

                    return GroundingResult(passed=True, reason=f"命中商品标题: {title[:12]}")

                if len(title) >= 4 and title[:4] in answer:  # 前缀命中

                    return GroundingResult(passed=True, reason=f"命中商品标题前缀: {title[:4]}")

            price = card.get("price")  # 价格

            if price is not None and str(price) in answer:  # 价格字符串命中

                return GroundingResult(passed=True, reason="命中检索商品价格")



        return GroundingResult(passed=False, reason="回答未引用任何检索商品")

