"""素材生成 - mock/live 工厂."""



from app.config import settings

from app.contexts.creative.domain.ports import ComplianceCheckerPort, CopyGeneratorPort

from app.contexts.creative.infrastructure.llm_mock import MockComplianceChecker, MockCopyGenerator

from app.infra.llm.client import LLMClient

from app.infra.llm.context_bridge import track_call

from app.infra.observability.metrics import MetricsCollector





def build_copy_generator(llm: LLMClient, metrics: MetricsCollector | None = None) -> CopyGeneratorPort:

    if settings.resolved_llm_mode() == "live":

        from app.contexts.creative.infrastructure.llm_live import LiveCopyGenerator

        return LiveCopyGenerator(llm, metrics=metrics)

    gen = MockCopyGenerator()

    gen.mode = "mock"  # type: ignore[attr-defined]

    track_call(metrics, context="creative", mode="mock")

    return gen





def build_compliance_checker(llm: LLMClient, metrics: MetricsCollector | None = None) -> ComplianceCheckerPort:

    if settings.resolved_llm_mode() == "live":

        from app.contexts.creative.infrastructure.llm_live import LiveComplianceChecker

        return LiveComplianceChecker(llm, metrics=metrics)

    checker = MockComplianceChecker()

    checker.mode = "mock"  # type: ignore[attr-defined]

    track_call(metrics, context="creative", mode="mock")

    return checker
