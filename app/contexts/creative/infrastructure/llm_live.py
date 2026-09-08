"""素材生成 - Live LLM 实现（接 Container.llm）."""



import json

import re

import uuid



from app.contexts.creative.domain.copy import ComplianceResult, CopyTemplate, CopyVariant, GeneratedCopy

from app.contexts.creative.infrastructure.llm_mock import MockComplianceChecker, MockCopyGenerator

from app.infra.llm.client import LLMClient

from app.infra.llm.context_bridge import track_call

from app.infra.observability.metrics import MetricsCollector





class LiveCopyGenerator:

    """Live 文案生成：LLM 输出 A/B 变体，失败降级 Mock."""



    mode = "live"



    def __init__(self, llm: LLMClient, *, metrics: MetricsCollector | None = None) -> None:

        self.llm = llm

        self.metrics = metrics

        self._fallback = MockCopyGenerator()

        self._fallback.mode = "mock"



    async def generate(

        self,

        *,

        product_name: str,

        template: str,

        brand_tone: str,

        keywords: list[str],

    ) -> GeneratedCopy:

        kw = "、".join(keywords) if keywords else "优质"

        prompt = (

            f"为跨境电商商品「{product_name}」生成 2 条 A/B 文案变体。"

            f"模板类型:{template}，品牌调性:{brand_tone}，关键词:{kw}。"

            '返回 JSON: {"variants":[{"variant_id":"A","text":"..."},{"variant_id":"B","text":"..."}]}'

        )

        try:

            resp = await self.llm.chat([{"role": "user", "content": prompt}], temperature=0.4)

            track_call(self.metrics, context="creative", mode="live")

            data = _parse_json(resp.get("content", ""))

            variants = [

                CopyVariant(

                    variant_id=str(v.get("variant_id", chr(65 + i))),

                    text=str(v.get("text", "")),

                    template=CopyTemplate(template if template in ("product_desc", "promo_banner", "social_post") else "product_desc"),

                )

                for i, v in enumerate(data.get("variants", [])[:2])

            ]

            if variants:

                return GeneratedCopy(request_id=str(uuid.uuid4()), product_name=product_name, variants=variants)

        except Exception:

            pass

        track_call(self.metrics, context="creative", mode="mock")

        return await self._fallback.generate(

            product_name=product_name, template=template, brand_tone=brand_tone, keywords=keywords,

        )





class LiveComplianceChecker:

    """Live 合规校验：LLM 判定 + 禁用词兜底."""



    mode = "live"



    def __init__(self, llm: LLMClient, *, metrics: MetricsCollector | None = None) -> None:

        self.llm = llm

        self.metrics = metrics

        self._fallback = MockComplianceChecker()

        self._fallback.mode = "mock"



    async def check(self, text: str, brand_lexicon: dict) -> ComplianceResult:

        forbidden = brand_lexicon.get("forbidden_words", [])

        prompt = (

            f"检查以下电商文案合规性，禁用词:{forbidden}。"

            f'文案:「{text}」。返回 JSON: {{"passed":true/false,"violations":[],"suggestions":[]}}'

        )

        try:

            resp = await self.llm.chat([{"role": "user", "content": prompt}], temperature=0.0)

            track_call(self.metrics, context="creative", mode="live")

            data = _parse_json(resp.get("content", ""))

            return ComplianceResult(

                passed=bool(data.get("passed", True)),

                violations=list(data.get("violations", [])),

                suggestions=list(data.get("suggestions", [])),

            )

        except Exception:

            track_call(self.metrics, context="creative", mode="mock")

            return await self._fallback.check(text, brand_lexicon)





def _parse_json(content: str) -> dict:

    content = content.strip()

    m = re.search(r"\{[\s\S]*\}", content)

    if not m:

        return {}

    return json.loads(m.group(0))
