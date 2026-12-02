"""数据中台上下文 - ORM 模型."""



from sqlalchemy import JSON, Boolean, Index, String  # 导入列类型与索引

from sqlalchemy.orm import Mapped, mapped_column  # 导入映射工具



from app.infra.persistence.base import Base, TimestampMixin  # 导入声明式基类与审计混入





# 数据源：按租户保存接入配置

class DataSourceModel(Base, TimestampMixin):

    """数据源：按租户保存接入配置."""



    __tablename__ = "dp_sources"  # 表名

    __table_args__ = (Index("ix_dp_sources_tenant", "tenant_id"),)  # 租户列表索引



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 数据源 ID

    name: Mapped[str] = mapped_column(String(256), nullable=False)  # 名称

    source_type: Mapped[str] = mapped_column(String(64), nullable=False)  # 接入类型

    config: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)  # 接入配置

    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)  # 是否启用





# 分层数据记录：ODS / DWD / DWS 与血缘

class DataRecordModel(Base, TimestampMixin):

    """分层数据记录：载荷、质量分与父记录血缘."""



    __tablename__ = "dp_records"  # 表名

    __table_args__ = (Index("ix_dp_records_tenant_layer", "tenant_id", "layer"),)  # 按层列表



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 记录 ID

    source_id: Mapped[str] = mapped_column(String(64), nullable=False)  # 来源数据源

    layer: Mapped[str] = mapped_column(String(16), nullable=False)  # 数据层

    record_type: Mapped[str] = mapped_column(String(64), nullable=False, default="generic")  # 记录类型

    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)  # 业务载荷

    quality: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 质量分

    parent_id: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 血缘父记录
