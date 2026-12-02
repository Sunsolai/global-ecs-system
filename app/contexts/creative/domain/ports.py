"""素材生成上下文 - 领域出站端口."""





from typing import Protocol, runtime_checkable  # 导入协议类型与运行时检查装饰器



from app.contexts.creative.domain.copy import ComplianceResult, GeneratedCopy  # 导入领域实体





# 文案历史仓储端口

@runtime_checkable

class CopyRepository(Protocol):

    """已生成文案的持久化端口."""



    async def save(self, copy: GeneratedCopy) -> None: ...



    async def get(self, request_id: str, tenant_id: str | None = None) -> GeneratedCopy | None: ...



    async def list_copies(self, tenant_id: str) -> list[GeneratedCopy]: ...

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
