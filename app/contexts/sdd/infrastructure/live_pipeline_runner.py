"""SDD - Live 流水线（每阶段调 Container.llm）."""



import json

import re

import time



from app.contexts.sdd.domain.run import PipelineStage, SddRun, STAGE_ORDER, StageResult

from app.contexts.sdd.infrastructure.pipeline_runner import MockPipelineRunner

from app.infra.llm.client import LLMClient

from app.infra.llm.context_bridge import track_call

from app.infra.observability.metrics import MetricsCollector





_STAGE_PROMPTS = {

    PipelineStage.SPEC: "解析规格需求，输出 parsed_requirements 列表与 complexity",

    PipelineStage.PLAN: "制定开发计划，输出 tasks 列表与 estimate_hours",

    PipelineStage.CODE: "估算代码产出，输出 files_generated 与 lines_of_code",

    PipelineStage.TEST: "设计测试，输出 tests_run/passed/failed",

    PipelineStage.REVIEW: "代码评审，输出 issues_found/severity/approved",

}





class LivePipelineRunner:

    mode = "live"



    def __init__(self, llm: LLMClient, *, metrics: MetricsCollector | None = None) -> None:

        self.llm = llm

        self.metrics = metrics

        self._fallback = MockPipelineRunner()

        self._fallback.mode = "mock"



    async def execute(self, run: SddRun) -> SddRun:

        prior: dict = {}

        try:

            for stage in STAGE_ORDER:

                started = time.monotonic()

                output = await self._run_stage(stage, run.spec_text, prior)

                elapsed_ms = int((time.monotonic() - started) * 1000)

                run.add_stage_result(StageResult(stage=stage, status="success", output={**output, "mode": "live"}, duration_ms=elapsed_ms))

                prior[stage.value] = output

            run.mark_completed()

            return run

        except Exception:

            run.stage_results.clear()

            track_call(self.metrics, context="sdd", mode="mock")

            fb = await self._fallback.execute(run)

            for sr in fb.stage_results:

                sr.output = {**(sr.output or {}), "mode": "mock"}

            return fb



    async def _run_stage(self, stage: PipelineStage, spec_text: str, prior: dict) -> dict:

        hint = _STAGE_PROMPTS[stage]

        prompt = (

            f"SDD 流水线阶段:{stage.value}。规格:\n{spec_text[:2000]}\n"

            f"前序产出:{json.dumps(prior, ensure_ascii=False)[:1500]}\n"

            f"任务:{hint}。仅返回 JSON 对象。"

        )

        resp = await self.llm.chat([{"role": "user", "content": prompt}], temperature=0.2)

        track_call(self.metrics, context="sdd", mode="live")

        return _parse_json(resp.get("content", "")) or {"stage": stage.value, "summary": resp.get("content", "")[:200]}





def _parse_json(content: str) -> dict:

    m = re.search(r"\{[\s\S]*\}", (content or "").strip())

    return json.loads(m.group(0)) if m else {}
