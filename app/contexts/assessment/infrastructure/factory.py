"""员工考核 - mock/live 工厂."""



from app.config import settings

from app.contexts.assessment.infrastructure.file_store import MockCustomerSimulator, MockReportGenerator

from app.contexts.assessment.infrastructure.llm_live import LiveCustomerSimulator, LiveReportGenerator

from app.infra.llm.client import LLMClient

from app.infra.llm.context_bridge import track_call

from app.infra.observability.metrics import MetricsCollector





def build_customer_simulator(llm: LLMClient, metrics: MetricsCollector | None = None):

    if settings.resolved_llm_mode() == "live":

        return LiveCustomerSimulator(llm, metrics=metrics)

    sim = MockCustomerSimulator()

    sim.mode = "mock"

    track_call(metrics, context="assessment", mode="mock")

    return sim





def build_report_generator(llm: LLMClient, metrics: MetricsCollector | None = None):

    if settings.resolved_llm_mode() == "live":

        return LiveReportGenerator(llm, metrics=metrics)

    gen = MockReportGenerator()

    gen.mode = "mock"

    track_call(metrics, context="assessment", mode="mock")

    return gen
