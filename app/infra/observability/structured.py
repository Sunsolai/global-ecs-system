"""结构化 JSON 日志输出."""





import json  # 导入 JSON 模块

import sys  # 导入标准输出

import time  # 导入时间戳

from typing import Any  # 导入类型注解



from app.config import settings  # 导入全局配置

from app.infra.context import current_context  # 导入当前请求上下文





# 结构化 JSON 日志器：输出到 stdout 供日志采集器抓取

class StructuredLogger:

    """将日志以 JSON 行格式写入 stdout，自动注入 trace_id 等上下文字段."""



    def __init__(self, *, enabled: bool | None = None) -> None:

        self.enabled = settings.observability_json_logs if enabled is None else enabled  # 是否启用



    # 写入一条结构化日志

    def log(self, level: str, message: str, **fields: Any) -> None:

        if not self.enabled:  # 关闭时不输出

            return

        ctx = current_context()  # 读取当前请求上下文

        record = {

            "timestamp": time.time(),  # Unix 时间戳

            "level": level.upper(),  # 日志级别

            "message": message,  # 人类可读消息

            "trace_id": ctx.trace_id,  # 全链路追踪 ID

            "tenant_id": ctx.tenant_id,  # 租户 ID

            "user_id": ctx.user_id,  # 用户 ID

            "session_id": ctx.session_id,  # 会话 ID

            **fields,  # 调用方附加字段

        }

        sys.stdout.write(json.dumps(record, ensure_ascii=False) + "\n")  # 写入一行 JSON

        sys.stdout.flush()  # 立即刷新避免缓冲延迟



    # 便捷方法：INFO 级别

    def info(self, message: str, **fields: Any) -> None:

        self.log("info", message, **fields)



    # 便捷方法：WARNING 级别

    def warning(self, message: str, **fields: Any) -> None:

        self.log("warning", message, **fields)



    # 便捷方法：ERROR 级别

    def error(self, message: str, **fields: Any) -> None:

        self.log("error", message, **fields)

