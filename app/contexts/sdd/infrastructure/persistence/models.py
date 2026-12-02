"""SDD 上下文 - ORM 模型."""



from sqlalchemy import JSON, Index, String, Text  # 导入列类型与索引

from sqlalchemy.orm import Mapped, mapped_column  # 导入映射工具



from app.infra.persistence.base import Base, TimestampMixin  # 导入声明式基类与审计混入





# SDD 流水线运行

class SddRunModel(Base, TimestampMixin):

    """规格驱动流水线运行与阶段产出."""



    __tablename__ = "sdd_runs"  # 表名

    __table_args__ = (Index("ix_sdd_runs_tenant_status", "tenant_id", "status"),)  # 按状态列表



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 运行 ID

    spec_text: Mapped[str] = mapped_column(Text, nullable=False)  # 规格文本

    status: Mapped[str] = mapped_column(String(32), nullable=False)  # 运行状态

    current_stage: Mapped[str | None] = mapped_column(String(32), nullable=True)  # 当前阶段

    stage_results: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # 阶段结果

    completed_at: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 完成时间
