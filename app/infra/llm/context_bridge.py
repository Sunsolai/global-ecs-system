"""上下文 LLM 工厂辅助 - mock/live 选择与指标打点."""



from app.config import settings

from app.infra.llm.client import LLMClient

from app.infra.observability.metrics import MetricsCollector





def resolved_mode() -> str:

    return settings.resolved_llm_mode()





def track_call(metrics: MetricsCollector | None, *, context: str, mode: str) -> None:

    if metrics:

        metrics.inc("context.llm.calls", labels={"context": context, "mode": mode})





def parse_llm_usage_ratio(metrics_snapshot: dict) -> dict[str, dict[str, float]]:

    """从 metrics 计数器解析各 context 的 mock/live 调用比."""

    counters = metrics_snapshot.get("counters", {})

    totals: dict[str, dict[str, float]] = {}

    for key, value in counters.items():

        if not key.startswith("context.llm.calls"):

            continue

        ctx = "unknown"

        mode = "unknown"

        if "context=" in key:

            for part in key.replace("context.llm.calls{", "").replace("}", "").split(","):

                if part.startswith('context="'):

                    ctx = part.split('"')[1]

                if part.startswith('mode="'):

                    mode = part.split('"')[1]

        totals.setdefault(ctx, {"mock": 0.0, "live": 0.0})

        if mode in totals[ctx]:

            totals[ctx][mode] += float(value)

    ratio: dict[str, dict[str, float]] = {}

    for ctx, modes in totals.items():

        total = modes["mock"] + modes["live"]

        ratio[ctx] = {

            "mock": modes["mock"],

            "live": modes["live"],

            "live_pct": round(modes["live"] / total * 100, 1) if total else 0.0,

        }

    return ratio
