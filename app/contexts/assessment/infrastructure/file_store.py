"""员工考核上下文 - 内存仓储与 Mock 模拟器."""





import json  # 导入 JSON 序列化

from dataclasses import asdict  # 导入 dataclass 转字典

from pathlib import Path  # 导入路径处理



from app.contexts.assessment.domain.session import (  # 导入领域实体

    AssessmentSession,

    CapabilityReport,

    DialogueTurn,

    RubricScore,

    SessionStatus,

)





# 默认存储目录

DEFAULT_STORE = Path("data/assessment_sessions")  # 考核会话 JSON 存储





# 会话实体转可序列化字典

def _session_to_dict(session: AssessmentSession) -> dict:

    data = {  # 手动序列化

        "id": session.id,

        "trainee_id": session.trainee_id,

        "scenario": session.scenario,

        "status": session.status.value,

        "dialogue": [asdict(t) for t in session.dialogue],

        "created_at": session.created_at,

        "tenant_id": session.tenant_id,

    }

    if session.report:  # 含报告时追加

        data["report"] = {  # 报告序列化

            "session_id": session.report.session_id,

            "overall_score": session.report.overall_score,

            "rubric_scores": [asdict(r) for r in session.report.rubric_scores],

            "strengths": session.report.strengths,

            "improvements": session.report.improvements,

            "generated_at": session.report.generated_at,

        }

    return data  # 返回字典





# 字典反序列化为会话实体

def _session_from_dict(data: dict) -> AssessmentSession:

    session = AssessmentSession(  # 重建会话

        id=data["id"],

        trainee_id=data["trainee_id"],

        scenario=data["scenario"],

        status=SessionStatus(data.get("status", "created")),

        dialogue=[DialogueTurn(**t) for t in data.get("dialogue", [])],

        created_at=data.get("created_at", ""),

        tenant_id=data.get("tenant_id", "default"),

    )

    if "report" in data:  # 含报告时重建

        rd = data["report"]

        session.report = CapabilityReport(  # 重建报告

            session_id=rd["session_id"],

            overall_score=rd["overall_score"],

            rubric_scores=[RubricScore(**r) for r in rd.get("rubric_scores", [])],

            strengths=rd.get("strengths", []),

            improvements=rd.get("improvements", []),

            generated_at=rd.get("generated_at", ""),

        )

    return session  # 返回实体





# JSON 文件考核会话仓储

class JsonSessionRepository:

    """将会话持久化到 data/assessment_sessions/."""





    def __init__(self, root: Path | None = None) -> None:

        self._root = root or DEFAULT_STORE  # 存储根目录

        self._root.mkdir(parents=True, exist_ok=True)  # 确保目录存在





    def _path(self, session_id: str) -> Path:

        return self._root / f"{session_id}.json"  # 一会话一文件





    async def save(self, session: AssessmentSession) -> None:

        self._path(session.id).write_text(  # 写入 JSON

            json.dumps(_session_to_dict(session), ensure_ascii=False, indent=2),

            encoding="utf-8",

        )





    async def get_by_id(self, session_id: str, tenant_id: str | None = None) -> AssessmentSession | None:

        path = self._path(session_id)  # 目标文件

        if not path.exists():

            return None  # 不存在

        session = _session_from_dict(json.loads(path.read_text(encoding="utf-8")))  # 反序列化

        if tenant_id is not None and session.tenant_id != tenant_id:  # 租户不匹配

            return None

        return session



    async def list_sessions(self, tenant_id: str) -> list[AssessmentSession]:

        sessions: list[AssessmentSession] = []  # 结果

        for path in sorted(self._root.glob("*.json")):  # 遍历文件

            session = _session_from_dict(json.loads(path.read_text(encoding="utf-8")))  # 反序列化

            if session.tenant_id == tenant_id:  # 仅本租户

                sessions.append(session)

        return sessions





# Mock 客户对话模拟器

class MockCustomerSimulator:

    """基于规则的内联客户对话模拟."""



    mode = "mock"





    _REPLIES = [  # 预设客户回复模板

        "这个价格能再优惠一点吗？",

        "发货到海外大概要多久？",

        "有没有其他颜色可以选？",

        "如果我批量采购，折扣是多少？",

    ]





    async def simulate_turn(

        self,

        *,

        scenario: str,

        dialogue_history: list[DialogueTurn],

        trainee_response: str,

    ) -> DialogueTurn:

        idx = len(dialogue_history) // 2  # 轮次索引

        reply = self._REPLIES[idx % len(self._REPLIES)]  # 循环取回复

        return DialogueTurn(role="customer", content=reply)  # 返回客户轮次





# Mock Rubric 报告生成器

class MockReportGenerator:

    """基于对话轮次的内联 Rubric 评分."""



    mode = "mock"





    _DIMENSIONS = ["产品知识", "沟通技巧", "异议处理", "成交引导"]  # 评分维度





    async def generate_report(self, session: AssessmentSession) -> CapabilityReport:

        turn_count = len(session.dialogue)  # 对话轮次

        base = min(60.0 + turn_count * 5, 95.0)  # 基础分随轮次递增

        rubric_scores = [  # 各维度得分

            RubricScore(

                dimension=dim,

                score=round(base + (idx * 2) % 10, 1),

                feedback=f"{dim}表现{'良好' if base >= 75 else '待加强'}",

            )

            for idx, dim in enumerate(self._DIMENSIONS)

        ]

        overall = round(sum(r.score for r in rubric_scores) / len(rubric_scores), 1)  # 综合分

        return CapabilityReport(  # 返回报告

            session_id=session.id,

            overall_score=overall,

            rubric_scores=rubric_scores,

            strengths=["响应及时", "态度友好"] if overall >= 75 else [],

            improvements=["加强产品卖点阐述"] if overall < 80 else [],

        )
