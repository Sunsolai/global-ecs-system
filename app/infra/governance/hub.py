"""工程治理门面：统一编排限流 / 重试 / 熔断 / 超时 / 配额."""





from collections.abc import Awaitable, Callable  # 导入可调用类型

from typing import Any, TypeVar  # 导入类型注解



from app.config import settings  # 导入全局配置

from app.infra.context import RequestContext, current_context  # 导入请求上下文

from app.infra.governance.circuit_breaker import CircuitBreaker, CircuitState  # 导入熔断器

from app.infra.governance.exceptions import (  # 导入治理异常

    CircuitOpenError,

    GovernanceError,

    OperationTimeout,

    QuotaExceeded,

    RateLimitExceeded,

)

from app.infra.governance.quota import TenantQuotaManager  # 导入租户配额

from app.infra.governance.rate_limiter import MultiRateLimiter  # 导入多维度限流

from app.infra.governance.retry import retry_async  # 导入重试执行器

from app.infra.governance.timeout import with_timeout  # 导入超时封装

from app.infra.observability.logger import MetricsCollector, TraceEvent, TraceLogger  # 导入可观测组件





T = TypeVar("T")  # 泛型返回类型





# 治理门面：对外提供 LLM 与工具调用的统一保护入口

class GovernanceHub:

    """编排限流、配额、熔断、重试与超时，并写入指标与追踪."""



    def __init__(

        self,

        *,

        metrics: MetricsCollector | None = None,

        trace: TraceLogger | None = None,

    ) -> None:

        self.metrics = metrics or MetricsCollector()  # 指标收集器

        self.trace = trace  # 可选追踪日志器

        self.rate_limiter = MultiRateLimiter(rpm=settings.rate_limit_rpm)  # 多维度限流

        self.quota = TenantQuotaManager(daily_calls=settings.tenant_quota_daily_calls)  # 租户日配额

        self.llm_breaker = CircuitBreaker(  # LLM 专用熔断器

            failure_threshold=settings.circuit_breaker_threshold,

            recovery_timeout=settings.circuit_breaker_timeout,

            half_open_max_calls=settings.circuit_breaker_half_open_probes,

            on_state_change=self._on_breaker_state_change,  # 状态变更埋点

        )

        self._breaker_metric_key = "governance.circuit_breaker.llm"  # 熔断指标前缀



    # 熔断状态变更时写入指标与追踪

    def _on_breaker_state_change(self, old: CircuitState, new: CircuitState) -> None:

        self.metrics.inc(f"{self._breaker_metric_key}.transition")  # 状态迁移计数

        self.metrics.inc(f"{self._breaker_metric_key}.state.{new.value}")  # 目标状态计数

        if self.trace:  # 有追踪器时记录事件

            ctx = current_context()  # 读取当前上下文

            self.trace.log(

                TraceEvent(

                    ctx.session_id or ctx.trace_id,  # 会话或追踪 ID

                    "governance.circuit_breaker",  # 事件类型

                    {"from": old.value, "to": new.value},  # 状态迁移详情

                )

            )



    # 记录治理事件到指标与追踪

    def _observe(self, event_type: str, payload: dict[str, Any] | None = None) -> None:

        self.metrics.inc(f"governance.{event_type}")  # 递增事件计数

        if self.trace:  # 可选追踪落盘

            ctx = current_context()  # 当前请求上下文

            self.trace.log(TraceEvent(ctx.session_id or ctx.trace_id, f"governance.{event_type}", payload or {}))



    # LLM 调用前：限流 + 配额预检

    async def _acquire_llm_slot(self, ctx: RequestContext) -> None:

        try:

            waits = await self.rate_limiter.acquire(ctx, block=False)  # 非阻塞限流

            if any(v > 0 for v in waits.values()):  # 需等待说明接近上限

                self._observe("rate_limit.wait", waits)  # 记录等待

        except RateLimitExceeded as exc:

            self._observe("rate_limit.exceeded", {"dimension": exc.dimension})  # 限流触发

            raise



        try:

            await self.quota.consume(ctx)  # 消耗租户日配额

        except QuotaExceeded:

            self._observe("quota.exceeded", {"tenant_id": ctx.tenant_id})  # 配额耗尽

            raise



    # 在治理保护下执行 LLM 调用：限流 → 配额 → 熔断 → 重试

    async def execute_llm(self, fn: Callable[[], Awaitable[T]], *, ctx: RequestContext | None = None) -> T:

        ctx = ctx or current_context()  # 默认取当前上下文

        await self._acquire_llm_slot(ctx)  # 准入检查



        async def _protected() -> T:

            return await self.llm_breaker.call(fn)  # 熔断保护



        try:

            result = await retry_async(  # 指数退避重试

                _protected,

                max_attempts=settings.retry_max_attempts,

            )

            self.metrics.inc("governance.llm.success")  # 成功计数

            return result

        except GovernanceError:

            self.metrics.inc("governance.llm.failure")  # 治理层失败

            raise

        except Exception:

            self.metrics.inc("governance.llm.failure")  # 业务/外部失败

            raise



    # 在治理保护下执行工具调用：限流 + 统一超时

    async def execute_tool(

        self,

        fn: Callable[[], Awaitable[T]],

        *,

        ctx: RequestContext | None = None,

        timeout: float | None = None,

        operation: str = "tool",

    ) -> T:

        ctx = ctx or current_context()  # 默认取当前上下文

        timeout = timeout if timeout is not None else settings.tool_timeout  # 默认工具超时



        try:

            await self.rate_limiter.acquire(ctx, block=False)  # 工具调用也计入限流

        except RateLimitExceeded as exc:

            self._observe("rate_limit.exceeded", {"dimension": exc.dimension, "scope": "tool"})  # 限流触发

            raise



        try:

            result = await with_timeout(fn, timeout, operation=operation)  # 统一超时

            self.metrics.inc("governance.tool.success")  # 成功计数

            return result

        except OperationTimeout:

            self._observe("tool.timeout", {"operation": operation, "timeout": timeout})  # 超时埋点

            raise

        except Exception:

            self.metrics.inc("governance.tool.failure")  # 失败计数

            raise



    # 导出治理组件快照，供健康检查或调试

    async def snapshot(self) -> dict[str, Any]:

        return {

            "circuit_breaker": self.llm_breaker.snapshot(),  # 熔断器状态

            "quota": await self.quota.snapshot(),  # 租户配额用量

        }

