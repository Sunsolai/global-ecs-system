"""安全审计日志."""





import json  # 导入 JSON 模块

import time  # 导入时间模块

from dataclasses import asdict, dataclass, field  # 导入数据类工具

from pathlib import Path  # 导入路径处理

from typing import Any  # 导入类型注解



from app.infra.context import RequestContext  # 导入请求上下文





# 单条审计事件

@dataclass

class AuditEvent:

    event_type: str  # 事件类型

    trace_id: str = ""  # 追踪 ID

    tenant_id: str = ""  # 租户 ID

    user_id: str = ""  # 用户 ID

    session_id: str = ""  # 会话 ID

    details: dict[str, Any] = field(default_factory=dict)  # 附加详情

    timestamp: float = field(default_factory=time.time)  # 事件时间戳





# 审计日志写入器：追加 JSONL 到 audit.jsonl

class AuditLogger:

    """记录认证、授权与租户隔离相关安全事件."""



    def __init__(self, log_dir: Path) -> None:

        self.log_dir = log_dir  # 日志目录

        self.log_dir.mkdir(parents=True, exist_ok=True)  # 确保存在

        self._path = self.log_dir / "audit.jsonl"  # 审计文件路径



    # 写入一条审计事件

    def log(self, event_type: str, ctx: RequestContext | None = None, **details: Any) -> None:

        event = AuditEvent(

            event_type=event_type,

            trace_id=ctx.trace_id if ctx else details.pop("trace_id", ""),

            tenant_id=ctx.tenant_id if ctx else details.pop("tenant_id", ""),

            user_id=ctx.user_id if ctx else details.pop("user_id", ""),

            session_id=ctx.session_id if ctx else details.pop("session_id", ""),

            details=details,

        )

        with self._path.open("a", encoding="utf-8") as f:  # 追加写入

            f.write(json.dumps(asdict(event), ensure_ascii=False) + "\n")  # 一行 JSON

