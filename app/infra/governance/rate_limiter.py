"""多维度滑动窗口限流器."""





import asyncio  # 导入异步 IO 模块

import time  # 导入单调时钟

from enum import Enum  # 导入枚举基类

from typing import Callable  # 导入可调用类型注解



from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.governance.exceptions import RateLimitExceeded  # 导入限流异常





# 限流维度枚举

class RateLimitDimension(str, Enum):

    GLOBAL = "global"  # 全局限流

    TENANT = "tenant"  # 按租户限流

    USER = "user"  # 按用户限流





# 单个维度的滑动窗口限流器

class SlidingWindowLimiter:

    """滑动窗口限流：在固定时间窗口内限制最大请求数."""



    def __init__(self, max_requests: int, window_seconds: float = 60.0) -> None:

        self.max_requests = max_requests  # 窗口内最大请求数

        self.window_seconds = window_seconds  # 窗口长度秒数

        self._timestamps: list[float] = []  # 请求到达时间戳列表

        self._lock = asyncio.Lock()  # 并发互斥锁



    # 清理过期时间戳

    def _prune(self, now: float) -> None:

        cutoff = now - self.window_seconds  # 窗口左边界

        self._timestamps = [ts for ts in self._timestamps if ts > cutoff]  # 保留窗口内记录



    # 获取需等待秒数；无需等待时返回 0

    def _wait_seconds(self, now: float) -> float:

        if len(self._timestamps) < self.max_requests:  # 未达上限

            return 0.0

        oldest = self._timestamps[0]  # 最早请求时间

        return max(0.0, oldest + self.window_seconds - now)  # 等到最早请求滑出窗口



    # 尝试获取配额；block=False 时超限立即抛异常

    async def acquire(self, *, block: bool = True) -> float:

        async with self._lock:  # 加锁保证计数原子性

            now = time.monotonic()  # 当前单调时间

            self._prune(now)  # 清理过期记录

            wait = self._wait_seconds(now)  # 计算需等待时间

            if wait > 0 and not block:  # 非阻塞模式且需等待

                raise RateLimitExceeded("sliding_window", retry_after=wait)  # 立即拒绝

            if wait > 0:  # 阻塞模式等待窗口释放

                await asyncio.sleep(wait)  # 等待最早请求滑出

                now = time.monotonic()  # 重新取时间

                self._prune(now)  # 再次清理

            self._timestamps.append(time.monotonic())  # 记录本次请求

            return wait  # 返回实际等待秒数





# 多维度限流门面：依次检查 global → tenant → user

class MultiRateLimiter:

    """按 global / tenant / user 三层滑动窗口依次限流."""



    def __init__(

        self,

        *,

        rpm: int,

        window_seconds: float = 60.0,

        tenant_key: Callable[[RequestContext], str] | None = None,

        user_key: Callable[[RequestContext], str] | None = None,

    ) -> None:

        self._global = SlidingWindowLimiter(rpm, window_seconds)  # 全局限流器

        self._tenant_limiters: dict[str, SlidingWindowLimiter] = {}  # 租户级限流器缓存

        self._user_limiters: dict[str, SlidingWindowLimiter] = {}  # 用户级限流器缓存

        self._rpm = rpm  # 各维度共用 RPM 配置

        self._window_seconds = window_seconds  # 窗口秒数

        self._tenant_key = tenant_key or (lambda ctx: ctx.tenant_id)  # 租户键提取

        self._user_key = user_key or (lambda ctx: f"{ctx.tenant_id}:{ctx.user_id}")  # 用户键提取

        self._lock = asyncio.Lock()  # 限流器字典扩容锁



    # 获取或创建指定维度的限流器实例

    async def _get_limiter(self, store: dict[str, SlidingWindowLimiter], key: str) -> SlidingWindowLimiter:

        limiter = store.get(key)  # 尝试读取已有实例

        if limiter is not None:  # 命中缓存

            return limiter

        async with self._lock:  # 加锁防止并发重复创建

            limiter = store.get(key)  # 双重检查

            if limiter is None:  # 仍未创建

                limiter = SlidingWindowLimiter(self._rpm, self._window_seconds)  # 新建限流器

                store[key] = limiter  # 写入缓存

            return limiter  # 返回实例



    # 按请求上下文依次通过三层限流

    async def acquire(self, ctx: RequestContext, *, block: bool = True) -> dict[str, float]:

        waits: dict[str, float] = {}  # 各维度等待秒数



        try:

            waits[RateLimitDimension.GLOBAL.value] = await self._global.acquire(block=block)  # 全局限流

        except RateLimitExceeded:

            raise RateLimitExceeded(RateLimitDimension.GLOBAL.value)  # 标注 global 维度



        tenant_key = self._tenant_key(ctx)  # 租户分区键

        tenant_limiter = await self._get_limiter(self._tenant_limiters, tenant_key)  # 租户限流器



        try:

            waits[RateLimitDimension.TENANT.value] = await tenant_limiter.acquire(block=block)  # 租户限流

        except RateLimitExceeded as exc:

            exc.dimension = RateLimitDimension.TENANT.value  # 覆盖维度标识

            raise



        user_key = self._user_key(ctx)  # 用户分区键

        user_limiter = await self._get_limiter(self._user_limiters, user_key)  # 用户限流器



        try:

            waits[RateLimitDimension.USER.value] = await user_limiter.acquire(block=block)  # 用户限流

        except RateLimitExceeded as exc:

            exc.dimension = RateLimitDimension.USER.value  # 覆盖维度标识

            raise



        return waits  # 返回各维度等待情况

