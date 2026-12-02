"""知识平台上下文 - ORM 模型."""



from sqlalchemy import JSON, Index, Integer, String  # 导入列类型与索引

from sqlalchemy.orm import Mapped, mapped_column  # 导入映射工具



from app.infra.persistence.base import Base, TimestampMixin  # 导入声明式基类与审计混入





# 知识资产

class KnowledgeAssetModel(Base, TimestampMixin):

    """多模态知识资产，按租户隔离."""



    __tablename__ = "kn_assets"  # 表名

    __table_args__ = (Index("ix_kn_assets_tenant_status", "tenant_id", "review_status"),)  # 按审核状态列表



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 资产 ID

    title: Mapped[str] = mapped_column(String(512), nullable=False)  # 标题

    modality: Mapped[str] = mapped_column(String(32), nullable=False)  # 模态

    content_uri: Mapped[str] = mapped_column(String(1024), nullable=False)  # 内容 URI

    metadata_json: Mapped[dict] = mapped_column("metadata", JSON, nullable=False, default=dict)  # 扩展元数据

    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)  # 版本

    review_status: Mapped[str] = mapped_column(String(32), nullable=False)  # 审核状态

    vector_id: Mapped[str | None] = mapped_column(String(128), nullable=True)  # 向量 ID
