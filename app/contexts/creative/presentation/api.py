"""素材生成上下文 - 表现层路由."""



from fastapi import APIRouter, Depends  # 导入路由与依赖

from pydantic import BaseModel, Field  # 导入请求模型



from app.composition import Container, get_container  # 导入依赖容器

from app.config import settings  # 导入配置

from app.contexts.creative.application.usecases import ComplianceCheckUseCase, GenerateCopyUseCase  # 导入用例

from app.contexts.creative.infrastructure.factory import build_compliance_checker, build_copy_generator  # 导入工厂

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.dependencies import get_auth_context  # 导入鉴权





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

async def generate_copy(

    req: GenerateRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    generator = build_copy_generator(container.llm, container.metrics)  # mock/live 工厂

    usecase = GenerateCopyUseCase(generator, container.bundle.creative)  # 生成并落库

    result = await usecase.execute(

        product_name=req.product_name,

        template=req.template,

        brand_tone=req.brand_tone,

        keywords=req.keywords,

        tenant_id=auth_ctx.tenant_id,

    )

    mode = getattr(generator, "mode", settings.resolved_llm_mode())

    return {

        "request_id": result.request_id,

        "product_name": result.product_name,

        "mode": mode,

        "variants": [

            {"variant_id": item.variant_id, "text": item.text, "template": item.template.value}

            for item in result.variants

        ],

    }





# 文案历史

@router.get("/copies")

async def list_copies(

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    copies = await container.bundle.creative.list_copies(auth_ctx.tenant_id)  # 本租户历史

    return {

        "copies": [

            {

                "request_id": item.request_id,

                "product_name": item.product_name,

                "template": item.template,

                "brand_tone": item.brand_tone,

                "created_at": item.created_at,

                "variants": [

                    {"variant_id": variant.variant_id, "text": variant.text, "template": variant.template.value}

                    for variant in item.variants

                ],

            }

            for item in copies

        ]

    }





# 品牌词典合规检查

@router.post("/compliance-check")

async def compliance_check(

    req: ComplianceRequest,

    container: Container = Depends(get_container),

):

    checker = build_compliance_checker(container.llm, container.metrics)  # mock/live 工厂

    usecase = ComplianceCheckUseCase(checker)  # 用例

    result = await usecase.execute(req.text, brand_lexicon=req.brand_lexicon)  # 检查

    return {

        "passed": result.passed,

        "violations": result.violations,

        "suggestions": result.suggestions,

        "mode": getattr(checker, "mode", settings.resolved_llm_mode()),

    }
