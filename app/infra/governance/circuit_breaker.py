"""三态熔断器：关闭 / 开启 / 半开探测."""





import asyncio  # 导入异步 IO 模块

import time  # 导入单调时钟

from collections.abc import Awaitable, Callable  # 导入可调用类型

from enum import Enum  # 导入枚举基类

from typing import Any, TypeVar  # 导入类型注解



from app.infra.governance.exceptions import CircuitOpenError  # 导入熔断异常





T = TypeVar("T")  # 泛型返回类型





# 熔断器三态枚举

class CircuitState(str, Enum):

    CLOSED = "closed"  # 正常放行

    OPEN = "open"  # 熔断拒绝

    HALF_OPEN = "half_open"  # 半开探测





# 连续失败达阈值后熔断，超时后半开限流探测

class CircuitBreaker:

    """三态熔断器：关闭 → 开启 → 半开（限探测配额）→ 关闭."""



    def __init__(

        self,

        *,

        failure_threshold: int = 5,

        recovery_timeout: float = 30.0,

        half_open_max_calls: int = 3,

        on_state_change: Callable[[CircuitState, CircuitState], None] | None = None,

    ) -> None:

        self.failure_threshold = failure_threshold  # 连续失败阈值

        self.recovery_timeout = recovery_timeout  # 开启态恢复等待秒数

        self.half_open_max_calls = half_open_max_calls  # 半开态最大探测次数

        self._on_state_change = on_state_change  # 状态变更回调

        self._state = CircuitState.CLOSED  # 当前状态

        self._failures = 0  # 连续失败计数

        self._opened_at = 0.0  # 进入开启态的时间戳

        self._half_open_calls = 0  # 半开态已用探测次数

        self._lock = asyncio.Lock()  # 状态变更互斥锁



    @property

    def state(self) -> CircuitState:

        return self._state  # 暴露当前状态



    # 触发状态变更回调

    def _emit_state_change(self, old: CircuitState, new: CircuitState) -> None:

        if old != new and self._on_state_change:  # 状态确实变化

            self._on_state_change(old, new)  # 通知观察者



    # 原子切换状态

    def _transition(self, new_state: CircuitState) -> None:

        old = self._state  # 记录旧状态

        self._state = new_state  # 写入新状态

        self._emit_state_change(old, new_state)  # 触发回调



    # 若开启态超时则自动转入半开

    async def _maybe_half_open(self) -> None:

        if self._state != CircuitState.OPEN:  # 非开启态无需处理

            return

        if time.monotonic() - self._opened_at >= self.recovery_timeout:  # 恢复等待期满

            self._transition(CircuitState.HALF_OPEN)  # 进入半开探测

            self._half_open_calls = 0  # 重置探测计数



    # 在熔断保护下执行异步调用

    async def call(self, fn: Callable[[], Awaitable[T]]) -> T:

        async with self._lock:  # 加锁检查准入

            await self._maybe_half_open()  # 尝试从开启转半开

            if self._state == CircuitState.OPEN:  # 仍处于开启态

                raise CircuitOpenError(CircuitState.OPEN.value)  # 拒绝调用

            if self._state == CircuitState.HALF_OPEN:  # 半开态限探测配额

                if self._half_open_calls >= self.half_open_max_calls:  # 配额耗尽

                    raise CircuitOpenError(CircuitState.HALF_OPEN.value)  # 拒绝额外探测

                self._half_open_calls += 1  # 占用一次探测配额



        try:

            result = await fn()  # 执行被保护调用

        except Exception:

            await self._record_failure()  # 失败计数与状态迁移

            raise



        await self._record_success()  # 成功则复位

        return result



    # 记录成功：清零失败计数，半开成功后关闭

    async def _record_success(self) -> None:

        async with self._lock:

            self._failures = 0  # 清零连续失败

            if self._state == CircuitState.HALF_OPEN:  # 半开探测成功

                self._half_open_calls = 0  # 重置探测计数

            self._transition(CircuitState.CLOSED)  # 恢复关闭态



    # 记录失败：半开失败立即开启，关闭态累计达阈值后开启

    async def _record_failure(self) -> None:

        async with self._lock:

            if self._state == CircuitState.HALF_OPEN:  # 半开探测失败

                self._half_open_calls = 0  # 重置探测计数

                self._transition(CircuitState.OPEN)  # 重新开启

                self._opened_at = time.monotonic()  # 记录开启时间

                return

            self._failures += 1  # 关闭态累加失败

            if self._failures >= self.failure_threshold:  # 达阈值

                self._transition(CircuitState.OPEN)  # 进入开启态

                self._opened_at = time.monotonic()  # 记录开启时间



    # 强制重置为关闭态，供测试或运维干预

    async def reset(self) -> None:

        async with self._lock:

            self._failures = 0  # 清零失败

            self._half_open_calls = 0  # 清零半开探测

            self._transition(CircuitState.CLOSED)  # 恢复关闭



    # 导出当前快照，供可观测性埋点

    def snapshot(self) -> dict[str, Any]:

        return {

            "state": self._state.value,  # 当前状态

            "failures": self._failures,  # 连续失败数

            "half_open_calls": self._half_open_calls,  # 半开已用探测

            "half_open_max_calls": self.half_open_max_calls,  # 半开探测上限

        }

