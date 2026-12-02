"""员工考核上下文 - ORM 模型."""



from sqlalchemy import JSON, Index, String, Text  # 导入列类型与索引

from sqlalchemy.orm import Mapped, mapped_column  # 导入映射工具



from app.infra.persistence.base import Base, TimestampMixin  # 导入声明式基类与审计混入





# 考核会话

class AssessmentSessionModel(Base, TimestampMixin):

    """考核会话、对话轮次与能力报告."""



    __tablename__ = "as_sessions"  # 表名

    __table_args__ = (Index("ix_as_sessions_tenant_status", "tenant_id", "status"),)  # 按状态列表



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 会话 ID

    trainee_id: Mapped[str] = mapped_column(String(128), nullable=False)  # 学员

    scenario: Mapped[str] = mapped_column(Text, nullable=False)  # 场景

    status: Mapped[str] = mapped_column(String(32), nullable=False)  # 状态

    dialogue: Mapped[list] = mapped_column(JSON, nullable=False, default=list)  # 对话

    report: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 能力报告
