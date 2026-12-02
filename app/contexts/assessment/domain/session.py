"""员工考核上下文 - 考核会话与评分领域实体."""





from dataclasses import dataclass, field  # 导入数据类与字段工厂

from datetime import datetime, timezone  # 导入日期时间与 UTC 时区

from enum import Enum  # 导入枚举基类





# 考核会话状态枚举

class SessionStatus(str, Enum):

    CREATED = "created"  # 已创建

    SIMULATING = "simulating"  # 模拟对话中

    COMPLETED = "completed"  # 已完成





# Rubric 评分维度

@dataclass

class RubricScore:

    dimension: str  # 评分维度名称

    score: float  # 得分（0-100）

    max_score: float = 100.0  # 满分

    feedback: str = ""  # 维度反馈





# 模拟对话轮次

@dataclass

class DialogueTurn:

    role: str  # 角色：customer / trainee

    content: str  # 对话内容

    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 时间戳





# 能力报告

@dataclass

class CapabilityReport:

    session_id: str  # 关联会话 ID

    overall_score: float  # 综合得分

    rubric_scores: list[RubricScore] = field(default_factory=list)  # 各维度得分

    strengths: list[str] = field(default_factory=list)  # 优势

    improvements: list[str] = field(default_factory=list)  # 待改进项

    generated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 生成时间





# 考核会话聚合根

@dataclass

class AssessmentSession:

    id: str  # 会话 ID

    trainee_id: str  # 被考核员工 ID

    scenario: str  # 考核场景描述

    status: SessionStatus = SessionStatus.CREATED  # 会话状态

    dialogue: list[DialogueTurn] = field(default_factory=list)  # 模拟对话记录

    report: CapabilityReport | None = None  # 能力报告

    tenant_id: str = "default"  # 所属租户

    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 创建时间





    # 追加对话轮次

    def add_turn(self, role: str, content: str) -> None:

        self.dialogue.append(DialogueTurn(role=role, content=content))  # 追加轮次

        self.status = SessionStatus.SIMULATING  # 标记为模拟中





    # 绑定能力报告并标记完成

    def complete(self, report: CapabilityReport) -> None:

        self.report = report  # 绑定报告

        self.status = SessionStatus.COMPLETED  # 标记完成
