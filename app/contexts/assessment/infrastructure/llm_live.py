"""员工考核 - Live LLM 实现."""



import json

import re



from app.contexts.assessment.domain.session import (

    AssessmentSession,

    CapabilityReport,

    DialogueTurn,

    RubricScore,

)

from app.contexts.assessment.infrastructure.file_store import MockCustomerSimulator, MockReportGenerator

from app.infra.llm.client import LLMClient

from app.infra.llm.context_bridge import track_call

from app.infra.observability.metrics import MetricsCollector





class LiveCustomerSimulator:

    mode = "live"



    def __init__(self, llm: LLMClient, *, metrics: MetricsCollector | None = None) -> None:

        self.llm = llm

        self.metrics = metrics

        self._fallback = MockCustomerSimulator()

        self._fallback.mode = "mock"



    async def simulate_turn(

        self,

        *,

        scenario: str,

        dialogue_history: list[DialogueTurn],

        trainee_response: str,

    ) -> DialogueTurn:

        history = "\n".join(f"{t.role}: {t.content}" for t in dialogue_history[-6:])

        prompt = (

            f"你是考核场景「{scenario}」中的客户。对话历史:\n{history}\n"

            f"学员回复:{trainee_response}\n请给出下一句客户回复（纯文本，50字内）。"

        )

        try:

            resp = await self.llm.chat([{"role": "user", "content": prompt}], temperature=0.6)

            track_call(self.metrics, context="assessment", mode="live")

            text = (resp.get("content") or "").strip()

            if text:

                return DialogueTurn(role="customer", content=text)

        except Exception:

            pass

        track_call(self.metrics, context="assessment", mode="mock")

        return await self._fallback.simulate_turn(

            scenario=scenario, dialogue_history=dialogue_history, trainee_response=trainee_response,

        )





class LiveReportGenerator:

    mode = "live"



    def __init__(self, llm: LLMClient, *, metrics: MetricsCollector | None = None) -> None:

        self.llm = llm

        self.metrics = metrics

        self._fallback = MockReportGenerator()

        self._fallback.mode = "mock"



    async def generate_report(self, session: AssessmentSession) -> CapabilityReport:

        dialogue = "\n".join(f"{t.role}: {t.content}" for t in session.dialogue)

        prompt = (

            f"根据销售对话评估学员能力。场景:{session.scenario}\n对话:\n{dialogue}\n"

            '返回 JSON: {"overall_score":85,"rubric_scores":[{"dimension":"产品知识","score":80,"feedback":"..."}],'

            '"strengths":["..."],"improvements":["..."]}'

        )

        try:

            resp = await self.llm.chat([{"role": "user", "content": prompt}], temperature=0.2)

            track_call(self.metrics, context="assessment", mode="live")

            data = _parse_json(resp.get("content", ""))

            rubric = [

                RubricScore(

                    dimension=str(r.get("dimension", "维度")),

                    score=float(r.get("score", 70)),

                    feedback=str(r.get("feedback", "")),

                )

                for r in data.get("rubric_scores", [])

            ]

            if rubric:

                from datetime import datetime, timezone

                return CapabilityReport(

                    session_id=session.id,

                    overall_score=float(data.get("overall_score", 75)),

                    rubric_scores=rubric,

                    strengths=list(data.get("strengths", [])),

                    improvements=list(data.get("improvements", [])),

                    generated_at=datetime.now(timezone.utc).isoformat(),

                )

        except Exception:

            pass

        track_call(self.metrics, context="assessment", mode="mock")

        return await self._fallback.generate_report(session)





def _parse_json(content: str) -> dict:

    m = re.search(r"\{[\s\S]*\}", content.strip())

    return json.loads(m.group(0)) if m else {}
