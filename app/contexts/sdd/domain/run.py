"""SDD 效能提升上下文 - 规格驱动流水线领域实体."""





from dataclasses import dataclass, field  # 导入数据类与字段工厂

from datetime import datetime, timezone  # 导入日期时间与 UTC 时区

from enum import Enum  # 导入枚举基类





# 流水线阶段枚举

class PipelineStage(str, Enum):

    SPEC = "spec"  # 规格解析

    PLAN = "plan"  # 计划生成

    CODE = "code"  # 代码生成

    TEST = "test"  # 测试执行

    REVIEW = "review"  # 代码评审





# 流水线阶段顺序

STAGE_ORDER = [  # 阶段执行顺序

    PipelineStage.SPEC,

    PipelineStage.PLAN,

    PipelineStage.CODE,

    PipelineStage.TEST,

    PipelineStage.REVIEW,

]





# 运行状态枚举

class RunStatus(str, Enum):

    PENDING = "pending"  # 待执行

    RUNNING = "running"  # 执行中

    COMPLETED = "completed"  # 已完成

    FAILED = "failed"  # 失败





# 阶段执行结果

@dataclass

class StageResult:

    stage: PipelineStage  # 阶段名称

    status: str  # success | failed

    output: dict = field(default_factory=dict)  # 阶段产出

    duration_ms: int = 0  # 耗时毫秒





# SDD 流水线运行聚合根

@dataclass

class SddRun:

    id: str  # 运行 ID

    spec_text: str  # 输入规格文本

    tenant_id: str = "default"  # 所属租户

    status: RunStatus = RunStatus.PENDING  # 运行状态

    current_stage: PipelineStage | None = None  # 当前阶段

    stage_results: list[StageResult] = field(default_factory=list)  # 各阶段结果

    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 创建时间

    completed_at: str | None = None  # 完成时间





    # 追加阶段结果

    def add_stage_result(self, result: StageResult) -> None:

        self.stage_results.append(result)  # 追加结果

        self.current_stage = result.stage  # 更新当前阶段

        if result.status == "failed":  # 阶段失败

            self.status = RunStatus.FAILED  # 标记运行失败





    # 标记运行完成

    def mark_completed(self) -> None:

        self.status = RunStatus.COMPLETED  # 流转为已完成

        self.completed_at = datetime.now(timezone.utc).isoformat()  # 记录完成时间
