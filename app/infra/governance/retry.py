"""指数退避重试（含抖动）与可重试异常判定."""





import asyncio  # 导入异步 IO 模块

import random  # 导入随机数，用于抖动

from collections.abc import Awaitable, Callable  # 导入可调用与异步可等待类型

from typing import TypeVar  # 导入泛型变量



from openai import APIConnectionError, APIStatusError, APITimeoutError, InternalServerError, RateLimitError  # 导入 OpenAI 异常类型



from app.infra.governance.exceptions import OperationTimeout  # 导入超时异常





T = TypeVar("T")  # 泛型返回类型





# 判定异常是否值得重试：429 / 5xx / 连接超时 vs 普通 4xx 不重试

def is_retryable(exc: Exception) -> bool:

    if isinstance(exc, (asyncio.TimeoutError, OperationTimeout, APIConnectionError, APITimeoutError, RateLimitError)):

        return True  # 超时与限流类错误可重试

    if isinstance(exc, InternalServerError):

        return True  # 5xx 服务端错误可重试

    if isinstance(exc, APIStatusError):

        if exc.status_code == 429:  # 显式 429

            return True

        if 500 <= exc.status_code < 600:  # 5xx 区间

            return True

        return False  # 其余 4xx 不可重试

    return False  # 未知异常默认不重试





# 计算带全量抖动的退避等待秒数

def _backoff_delay(attempt: int, *, base_delay: float, max_delay: float) -> float:

    cap = min(max_delay, base_delay * (2 ** attempt))  # 指数上限

    return random.uniform(0.0, cap)  # 全量抖动：均匀分布于 [0, cap]





# 异步重试执行器：指数退避 + 抖动 + 可重试白名单

async def retry_async(

    fn: Callable[[], Awaitable[T]],

    *,

    max_attempts: int = 3,

    base_delay: float = 0.5,

    max_delay: float = 8.0,

    retryable: Callable[[Exception], bool] | None = None,

) -> T:

    retryable_fn = retryable or is_retryable  # 默认使用内置白名单

    last_exc: Exception | None = None  # 记录最后一次异常



    for attempt in range(max_attempts):  # 逐次尝试

        try:

            return await fn()  # 成功则直接返回

        except Exception as exc:

            last_exc = exc  # 保存异常

            if not retryable_fn(exc):  # 不可重试则立即抛出

                raise

            if attempt == max_attempts - 1:  # 已达最大次数

                break

            await asyncio.sleep(_backoff_delay(attempt, base_delay=base_delay, max_delay=max_delay))  # 抖动退避



    assert last_exc is not None  # 理论上不会为空

    raise last_exc  # 重试耗尽后抛出最后异常

