"""素材生成上下文 - 领域出站端口."""





from typing import Protocol, runtime_checkable  # 导入协议类型与运行时检查装饰器



from app.contexts.creative.domain.copy import ComplianceResult, GeneratedCopy  # 导入领域实体





# 文案生成端口：屏蔽 LLM 具体实现

@runtime_checkable

class CopyGeneratorPort(Protocol):

    """文案生成端口：按模板生成 A/B 变体."""





    # 生成多版本文案

    async def generate(

        self,

        *,

        product_name: str,

        template: str,

        brand_tone: str,

        keywords: list[str],

    ) -> GeneratedCopy: ...





# 合规校验端口

@runtime_checkable

class ComplianceCheckerPort(Protocol):

    """品牌词典合规校验端口."""





    # 检查文案是否含禁用词

    async def check(self, text: str, brand_lexicon: dict) -> ComplianceResult: ...
