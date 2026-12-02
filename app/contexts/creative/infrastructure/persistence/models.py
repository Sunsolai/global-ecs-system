"""素材生成上下文 - ORM 模型."""



from sqlalchemy import JSON, Index, String  # 导入列类型与索引

from sqlalchemy.orm import Mapped, mapped_column  # 导入映射工具



from app.infra.persistence.base import Base, TimestampMixin  # 导入声明式基类与审计混入





# 已生成文案

class GeneratedCopyModel(Base, TimestampMixin):

    """运营文案生成结果，按租户保存历史."""



    __tablename__ = "cr_copies"  # 表名

    __table_args__ = (Index("ix_cr_copies_tenant", "tenant_id"),)  # 租户列表索引



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 请求 ID

    product_name: Mapped[str] = mapped_column(String(512), nullable=False)  # 商品名称

    template: Mapped[str] = mapped_column(String(64), nullable=False)  # 模板

    brand_tone: Mapped[str] = mapped_column(String(64), nullable=False, default="professional")  # 调性

    keywords: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # 关键词

    variants: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # A/B 变体

    compliance: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 合规结果
