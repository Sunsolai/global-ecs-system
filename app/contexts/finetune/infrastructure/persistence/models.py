"""模型微调上下文 - ORM 模型."""



from sqlalchemy import JSON, Index, Integer, String, Text  # 导入列类型与索引

from sqlalchemy.orm import Mapped, mapped_column  # 导入映射工具



from app.infra.persistence.base import Base, TimestampMixin  # 导入声明式基类与审计混入





# 微调数据集元数据。样本文件仍在磁盘

class FinetuneDatasetModel(Base, TimestampMixin):

    """SFT/DPO 数据集元数据."""



    __tablename__ = "ft_datasets"  # 表名

    __table_args__ = (Index("ix_ft_datasets_tenant", "tenant_id"),)  # 租户列表索引



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 数据集 ID

    name: Mapped[str] = mapped_column(String(256), nullable=False)  # 名称

    format: Mapped[str] = mapped_column(String(16), nullable=False)  # sft | dpo

    record_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)  # 条数

    source_query: Mapped[str] = mapped_column(Text, nullable=False, default="")  # 来源查询

    file_path: Mapped[str] = mapped_column(String(1024), nullable=False, default="")  # 文件路径





# LoRA 微调任务

class FinetuneJobModel(Base, TimestampMixin):

    """LoRA 任务状态与指标."""



    __tablename__ = "ft_jobs"  # 表名

    __table_args__ = (Index("ix_ft_jobs_tenant_status", "tenant_id", "status"),)  # 按状态列表



    tenant_id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 租户

    id: Mapped[str] = mapped_column(String(64), primary_key=True)  # 任务 ID

    dataset_id: Mapped[str] = mapped_column(String(64), nullable=False)  # 数据集

    base_model: Mapped[str] = mapped_column(String(128), nullable=False)  # 基座模型

    lora_rank: Mapped[int] = mapped_column(Integer, nullable=False, default=8)  # LoRA 秩

    status: Mapped[str] = mapped_column(String(32), nullable=False)  # 状态

    metrics: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)  # 指标

    ab_compare: Mapped[dict | None] = mapped_column(JSON, nullable=True)  # A/B 对比

    completed_at: Mapped[str | None] = mapped_column(String(64), nullable=True)  # 完成时间
