"""素材生成上下文 - 文案与合规领域实体."""





from dataclasses import dataclass, field  # 导入数据类与字段工厂

from datetime import datetime, timezone  # 导入时间

from enum import Enum  # 导入枚举基类





# 文案模板类型枚举

class CopyTemplate(str, Enum):

    PRODUCT_DESC = "product_desc"  # 商品描述

    PROMO_BANNER = "promo_banner"  # 促销横幅

    SOCIAL_POST = "social_post"  # 社媒帖子





# 合规检查结果

@dataclass

class ComplianceResult:

    passed: bool  # 是否通过

    violations: list[str] = field(default_factory=list)  # 违规词列表

    suggestions: list[str] = field(default_factory=list)  # 修改建议





# 生成的文案变体（A/B）

@dataclass

class CopyVariant:

    variant_id: str  # 变体 ID（A/B/C...）

    text: str  # 文案正文

    template: CopyTemplate  # 所用模板





# 文案生成结果聚合

@dataclass

class GeneratedCopy:

    request_id: str  # 请求 ID

    product_name: str  # 商品名称

    tenant_id: str = "default"  # 所属租户

    template: str = "product_desc"  # 模板标识

    brand_tone: str = "professional"  # 品牌调性

    keywords: list[str] = field(default_factory=list)  # 关键词

    variants: list[CopyVariant] = field(default_factory=list)  # A/B 变体列表

    compliance: ComplianceResult | None = None  # 合规检查结果

    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 创建时间
