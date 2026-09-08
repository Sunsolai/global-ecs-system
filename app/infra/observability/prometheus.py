"""Prometheus 文本格式导出辅助."""





from app.infra.observability.metrics import MetricsCollector  # 导入指标收集器





# 将指标收集器渲染为 Prometheus 文本

def render_prometheus(metrics: MetricsCollector) -> str:

    return metrics.prometheus_text()  # 委托收集器导出

