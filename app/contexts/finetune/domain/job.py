"""模型微调上下文 - 数据集与任务领域实体."""





from dataclasses import dataclass, field  # 导入数据类与字段工厂

from datetime import datetime, timezone  # 导入日期时间与 UTC 时区

from enum import Enum  # 导入枚举基类





# 数据集格式枚举

class DatasetFormat(str, Enum):

    SFT = "sft"  # 监督微调格式

    DPO = "dpo"  # 偏好对齐格式





# 微调任务状态枚举

class JobStatus(str, Enum):

    PENDING = "pending"  # 排队中

    RUNNING = "running"  # 训练中

    COMPLETED = "completed"  # 已完成

    BLOCKED = "blocked"  # Harness 门禁阻断

    FAILED = "failed"  # 失败





# 微调数据集

@dataclass

class FinetuneDataset:

    id: str  # 数据集 ID

    name: str  # 数据集名称

    format: DatasetFormat  # SFT 或 DPO

    record_count: int  # 记录条数

    source_query: str  # 来源查询条件

    file_path: str  # 数据集文件路径

    tenant_id: str = "default"  # 所属租户

    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 创建时间





# LoRA 微调任务

@dataclass

class FinetuneJob:

    id: str  # 任务 ID

    dataset_id: str  # 关联数据集 ID

    base_model: str  # 基座模型名称

    lora_rank: int  # LoRA 秩

    status: JobStatus = JobStatus.PENDING  # 任务状态

    metrics: dict = field(default_factory=dict)  # 训练指标

    ab_compare: dict | None = None  # A/B 对比结果

    tenant_id: str = "default"  # 所属租户

    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 创建时间

    completed_at: str | None = None  # 完成时间





    # 标记任务运行中

    def mark_running(self) -> None:

        self.status = JobStatus.RUNNING  # 流转为运行中





    # 标记任务完成并绑定指标

    def mark_completed(self, metrics: dict, ab_compare: dict | None = None) -> None:

        self.status = JobStatus.COMPLETED  # 流转为已完成

        self.metrics = metrics  # 绑定指标

        self.ab_compare = ab_compare  # 绑定 A/B 对比

        self.completed_at = datetime.now(timezone.utc).isoformat()  # 记录完成时间



    def mark_blocked(self, ab_compare: dict | None = None) -> None:

        self.status = JobStatus.BLOCKED  # Harness 门禁未通过

        if ab_compare is not None:

            self.ab_compare = ab_compare

        self.completed_at = datetime.now(timezone.utc).isoformat()
