"""平台异步任务与 Worker 游标."""



from sqlalchemy import Index, Integer, JSON, String, Text  # 导入列类型与索引

from sqlalchemy.orm import Mapped, mapped_column  # 导入映射工具



from app.infra.persistence.base import Base, TimestampMixin  # 导入声明式基类与审计混入





# 跨上下文异步任务

class PlatformJobModel(Base, TimestampMixin):

    """Worker 消费的任务事实来源."""



    __tablename__ = "platform_jobs"  # 表名

    __table_args__ = (

        Index("ix_platform_jobs_tenant_status", "tenant_id", "status"),  # 按租户与状态

        Index("ix_platform_jobs_status", "status"),  # Worker 扫描 pending

    )



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 任务 ID

    topic: Mapped[str] = mapped_column(String(64), nullable=False)  # 事件主题

    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")  # 状态

    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)  # 入队参数

    result: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # 执行结果

    error: Mapped[str] = mapped_column(Text, nullable=False, default="")  # 失败原因

    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # 已尝试次数

    resource_id: Mapped[str] = mapped_column(String(64), nullable=False, default="")  # 关联聚合 ID





# Worker 消费游标

class WorkerOffsetModel(Base, TimestampMixin):

    """每个主题已读到的消息 ID."""



    __tablename__ = "worker_offsets"  # 表名



    topic: Mapped[str] = mapped_column(String(64), primary_key=True)  # 主题

    last_id: Mapped[str] = mapped_column(String(128), nullable=False, default="")  # 上次消息 ID
