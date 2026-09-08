"""SDD - mock/live 工厂."""



from app.config import settings

from app.contexts.sdd.infrastructure.live_pipeline_runner import LivePipelineRunner

from app.contexts.sdd.infrastructure.pipeline_runner import MockPipelineRunner

from app.infra.llm.client import LLMClient

from app.infra.llm.context_bridge import track_call

from app.infra.observability.metrics import MetricsCollector





def build_pipeline_runner(llm: LLMClient, metrics: MetricsCollector | None = None):

    if settings.resolved_llm_mode() == "live":

        return LivePipelineRunner(llm, metrics=metrics)

    runner = MockPipelineRunner()

    runner.mode = "mock"

    track_call(metrics, context="sdd", mode="mock")

    return runner
