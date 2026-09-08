"""按租户的日调用配额管理."""





import asyncio  # 导入异步 IO 模块

import time  # 导入时间模块

from dataclasses import dataclass  # 导入数据类

from datetime import datetime, timezone  # 导入 UTC 日期时间



from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.governance.exceptions import QuotaExceeded  # 导入配额异常





# 单个租户在某自然日的用量计数

@dataclass

class _TenantUsage:

    day_key: str  # UTC 自然日键，格式 YYYY-MM-DD

    used: int = 0  # 已消耗调用次数





# 内存版租户日配额管理器（后续可替换为 Redis / DB 持久化）

class TenantQuotaManager:

    """按租户统计 UTC 自然日调用量，超限拒绝."""



    def __init__(self, *, daily_calls: int) -> None:

        self.daily_calls = daily_calls  # 每租户每日调用上限

        self._usage: dict[str, _TenantUsage] = {}  # tenant_id -> 用量

        self._lock = asyncio.Lock()  # 并发互斥锁



    # 生成当前 UTC 自然日键

    @staticmethod

    def _today_key() -> str:

        return datetime.now(timezone.utc).strftime("%Y-%m-%d")  # YYYY-MM-DD



    # 获取或初始化租户用量记录，跨日自动重置

    def _get_usage(self, tenant_id: str) -> _TenantUsage:

        today = self._today_key()  # 当前 UTC 日

        usage = self._usage.get(tenant_id)  # 读取已有记录

        if usage is None or usage.day_key != today:  # 不存在或跨日

            usage = _TenantUsage(day_key=today)  # 新建当日计数

            self._usage[tenant_id] = usage  # 写入缓存

        return usage  # 返回用量对象



    # 消耗一次配额；units 默认为 1，可用于按成本加权

    async def consume(self, ctx: RequestContext, *, units: int = 1) -> None:

        async with self._lock:  # 加锁保证计数原子性

            usage = self._get_usage(ctx.tenant_id)  # 获取租户用量

            if usage.used + units > self.daily_calls:  # 超出日配额

                raise QuotaExceeded(ctx.tenant_id, self.daily_calls)  # 拒绝调用

            usage.used += units  # 累加用量



    # 查询租户当日剩余配额

    async def remaining(self, tenant_id: str) -> int:

        async with self._lock:

            usage = self._get_usage(tenant_id)  # 获取用量

            return max(0, self.daily_calls - usage.used)  # 计算剩余



    # 导出全部租户用量快照

    async def snapshot(self) -> dict[str, dict[str, int | str]]:

        async with self._lock:

            return {

                tenant_id: {"day": usage.day_key, "used": usage.used, "limit": self.daily_calls}

                for tenant_id, usage in self._usage.items()

            }

