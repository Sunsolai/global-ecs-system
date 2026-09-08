"""Tracing 与指标（TraceLogger + 兼容 re-export）."""





import json  # 导入 JSON 序列化模块

import time  # 导入时间模块

from dataclasses import asdict, dataclass, field  # 导入数据类工具

from pathlib import Path  # 导入路径处理模块

from typing import Any  # 导入任意类型注解



from app.infra.context import current_context  # 导入当前请求上下文

from app.infra.observability.metrics import MetricsCollector  # 导入指标收集器（兼容 re-export）

from app.infra.observability.structured import StructuredLogger  # 导入结构化日志器





# 兼容旧 import 路径：from app.infra.observability.logger import MetricsCollector

__all__ = ["TraceEvent", "TraceLogger", "MetricsCollector"]





# 单条追踪事件数据结构（含 trace_id 等上下文字段）

@dataclass

class TraceEvent:

    session_id: str  # 关联会话 ID

    event_type: str  # 事件类型标识

    payload: dict[str, Any] = field(default_factory=dict)  # 事件负载数据

    timestamp: float = field(default_factory=time.time)  # 事件发生时间戳

    trace_id: str = ""  # 全链路追踪 ID

    tenant_id: str = ""  # 租户 ID

    user_id: str = ""  # 用户 ID





# 追踪日志写入器：JSONL 落盘 + 结构化 stdout 双写

class TraceLogger:

    """按会话写入 JSONL 追踪文件，并同步输出结构化日志."""



    def __init__(self, log_dir: Path, *, structured: StructuredLogger | None = None) -> None:

        self.log_dir = log_dir  # 保存日志目录路径

        self.log_dir.mkdir(parents=True, exist_ok=True)  # 确保目录存在

        self.structured = structured or StructuredLogger()  # 结构化日志器



    # 自动从 RequestContext 补全 trace_id 等字段

    @staticmethod

    def _enrich(event: TraceEvent) -> TraceEvent:

        ctx = current_context()  # 读取当前上下文

        if not event.trace_id:  # 未显式传入时补全

            event.trace_id = ctx.trace_id

        if not event.tenant_id:

            event.tenant_id = ctx.tenant_id

        if not event.user_id:

            event.user_id = ctx.user_id

        if not event.session_id:

            event.session_id = ctx.session_id or ctx.trace_id  # 会话缺失时回退 trace_id

        return event  # 返回补全后事件



    # 将追踪事件追加写入会话专属 JSONL 并输出结构化日志

    def log(self, event: TraceEvent) -> None:

        event = self._enrich(event)  # 补全上下文字段

        path = self.log_dir / f"{event.session_id}.jsonl"  # 按 session_id 分文件

        with path.open("a", encoding="utf-8") as f:  # 以追加模式打开

            f.write(json.dumps(asdict(event), ensure_ascii=False) + "\n")  # 写入一行 JSON

        self.structured.info(  # 同步结构化 stdout

            event.event_type,

            event_type=event.event_type,

            session_id=event.session_id,

            payload=event.payload,

        )

