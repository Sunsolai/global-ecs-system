"""素材生成上下文 - LLM Mock 实现（无 API Key 时使用）."""





import uuid  # 导入 UUID 生成



from app.contexts.creative.domain.copy import (  # 导入领域实体

    ComplianceResult,

    CopyTemplate,

    CopyVariant,

    GeneratedCopy,

)





# 模板 Mock 文案规则

_MOCK_TEMPLATES = {  # 各模板 Mock 文案骨架

    "product_desc": "【{product}】{keywords} — 品质之选，{tone}风格呈现。",

    "promo_banner": "限时特惠 | {product} | {keywords} 立享优惠！",

    "social_post": "发现好物 #{product} ✨ {keywords} #跨境电商",

}





# 变体后缀用于 A/B 区分

_VARIANT_SUFFIXES = ["", "（精选版）", "（Pro版）"]  # A/B/C 后缀





# Mock 文案生成器：无 LLM API Key 时的内联规则实现

class MockCopyGenerator:

    """基于模板规则的内联 Mock 文案生成器."""



    mode = "mock"





    # 生成 A/B 变体文案

    async def generate(

        self,

        *,

        product_name: str,

        template: str,

        brand_tone: str,

        keywords: list[str],

    ) -> GeneratedCopy:

        tpl_key = template if template in _MOCK_TEMPLATES else "product_desc"  # 回退默认模板

        skeleton = _MOCK_TEMPLATES[tpl_key]  # 取模板骨架

        kw_text = "、".join(keywords) if keywords else "优质好物"  # 关键词拼接

        variants: list[CopyVariant] = []  # 变体列表

        for idx, suffix in enumerate(_VARIANT_SUFFIXES[:2]):  # A/B 两个变体

            label = chr(65 + idx)  # A, B

            body = skeleton.format(product=product_name + suffix, keywords=kw_text, tone=brand_tone)  # 填充模板

            variants.append(CopyVariant(variant_id=label, text=body, template=CopyTemplate(tpl_key)))  # 追加变体

        return GeneratedCopy(  # 返回生成结果

            request_id=str(uuid.uuid4()),

            product_name=product_name,

            variants=variants,

        )





# Mock 合规校验器

class MockComplianceChecker:

    """基于禁用词列表的内联合规校验."""



    mode = "mock"





    # 检查文案合规性

    async def check(self, text: str, brand_lexicon: dict) -> ComplianceResult:

        forbidden = brand_lexicon.get("forbidden_words", [])  # 禁用词列表

        violations = [word for word in forbidden if word in text]  # 命中禁用词

        suggestions = [f"请移除或替换「{v}」" for v in violations]  # 修改建议

        return ComplianceResult(  # 返回检查结果

            passed=len(violations) == 0,

            violations=violations,

            suggestions=suggestions,

        )
