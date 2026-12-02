"""素材生成上下文 - 应用用例."""





from app.contexts.creative.domain.copy import ComplianceResult, GeneratedCopy  # 导入领域实体

from app.contexts.creative.domain.ports import ComplianceCheckerPort, CopyGeneratorPort, CopyRepository  # 导入端口





# 默认品牌词典（MVP 内置）

DEFAULT_BRAND_LEXICON = {  # 品牌合规词典

    "forbidden_words": ["最便宜", "全网第一", "假一赔十", "国家级"],  # 禁用词

    "required_phrases": [],  # 必含短语（可选）

    "tone": "professional",  # 品牌调性

}





# 文案生成用例

class GenerateCopyUseCase:

    """按模板生成 A/B 文案变体."""





    def __init__(self, generator: CopyGeneratorPort, repo: CopyRepository | None = None) -> None:

        self._generator = generator  # 注入生成器

        self._repo = repo  # 可选文案仓储





    # 执行文案生成

    async def execute(

        self,

        *,

        product_name: str,

        template: str,

        brand_tone: str = "professional",

        keywords: list[str] | None = None,

        tenant_id: str = "default",

    ) -> GeneratedCopy:

        result = await self._generator.generate(  # 委托生成器

            product_name=product_name,

            template=template,

            brand_tone=brand_tone,

            keywords=keywords or [],

        )

        result.tenant_id = tenant_id  # 写入租户

        result.template = template  # 记录模板

        result.brand_tone = brand_tone  # 记录调性

        result.keywords = list(keywords or [])  # 记录关键词

        if self._repo is not None:  # 有仓储时保存历史

            await self._repo.save(result)

        return result





# 合规校验用例

class ComplianceCheckUseCase:

    """对文案执行品牌词典合规检查."""





    def __init__(self, checker: ComplianceCheckerPort) -> None:

        self._checker = checker  # 注入校验器





    # 执行合规检查

    async def execute(self, text: str, brand_lexicon: dict | None = None) -> ComplianceResult:

        lexicon = brand_lexicon or DEFAULT_BRAND_LEXICON  # 默认词典

        return await self._checker.check(text, lexicon)  # 委托校验
