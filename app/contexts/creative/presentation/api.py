"""素材生成上下文 - 表现层路由."""





from fastapi import APIRouter, Depends  # 导入路由与依赖

from pydantic import BaseModel, Field  # 导入请求模型



from app.composition import Container, get_container  # 导入依赖容器

from app.contexts.creative.application.usecases import ComplianceCheckUseCase, GenerateCopyUseCase  # 导入用例

from app.contexts.creative.infrastructure.factory import build_compliance_checker, build_copy_generator  # 导入工厂

from app.config import settings  # 导入配置





router = APIRouter(prefix="/creative", tags=["creative"])  # 素材生成路由器





# 文案生成请求体

class GenerateRequest(BaseModel):

    product_name: str  # 商品名称

    template: str = Field(default="product_desc", description="product_desc | promo_banner | social_post")  # 模板

    brand_tone: str = Field(default="professional")  # 品牌调性

    keywords: list[str] = Field(default_factory=list)  # 关键词





# 合规检查请求体

class ComplianceRequest(BaseModel):

    text: str  # 待检文案

    brand_lexicon: dict | None = None  # 可选自定义词典





# 生成运营文案（含 A/B 变体）

@router.post("/generate")

async def generate_copy(req: GenerateRequest, container: Container = Depends(get_container)):

    generator = build_copy_generator(container.llm, container.metrics)  # mock/live 工厂

    usecase = GenerateCopyUseCase(generator)

    result = await usecase.execute(

        product_name=req.product_name,

        template=req.template,

        brand_tone=req.brand_tone,

        keywords=req.keywords,

    )

    mode = getattr(generator, "mode", settings.resolved_llm_mode())

    return {

        "request_id": result.request_id,

        "product_name": result.product_name,

        "mode": mode,

        "variants": [

            {"variant_id": v.variant_id, "text": v.text, "template": v.template.value}

            for v in result.variants

        ],

    }





# 品牌词典合规检查

@router.post("/compliance-check")

async def compliance_check(req: ComplianceRequest, container: Container = Depends(get_container)):

    checker = build_compliance_checker(container.llm, container.metrics)

    usecase = ComplianceCheckUseCase(checker)

    result = await usecase.execute(req.text, brand_lexicon=req.brand_lexicon)

    return {

        "passed": result.passed,

        "violations": result.violations,

        "suggestions": result.suggestions,

        "mode": getattr(checker, "mode", settings.resolved_llm_mode()),

    }
