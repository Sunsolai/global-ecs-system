"""context_bridge mock/live 比例解析单元测试."""

from app.infra.llm.context_bridge import parse_llm_usage_ratio, track_call

from app.infra.observability.metrics import MetricsCollector





def test_parse_llm_usage_ratio() -> None:

    snapshot = {

        "counters": {

            'context.llm.calls{context="creative",mode="live"}': 1.0,

            'context.llm.calls{context="creative",mode="mock"}': 3.0,

            'context.llm.calls{context="sdd",mode="mock"}': 2.0,

        }

    }

    ratio = parse_llm_usage_ratio(snapshot)

    assert ratio["creative"]["mock"] == 3.0

    assert ratio["creative"]["live"] == 1.0

    assert ratio["creative"]["live_pct"] == 25.0

    assert ratio["sdd"]["live_pct"] == 0.0





def test_track_call_increments_metrics() -> None:

    metrics = MetricsCollector()

    track_call(metrics, context="creative", mode="mock")

    track_call(metrics, context="creative", mode="mock")

    snap = metrics.snapshot()

    key = 'context.llm.calls{context="creative",mode="mock"}'

    assert snap["counters"][key] == 2.0
