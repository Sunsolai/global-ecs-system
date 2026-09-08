"""统一超时封装."""





import asyncio  # 导入异步 IO 模块

from collections.abc import Awaitable, Callable  # 导入可调用类型

from typing import TypeVar  # 导入泛型变量



from app.infra.governance.exceptions import OperationTimeout  # 导入超时异常





T = TypeVar("T")  # 泛型返回类型





# 对异步调用施加统一超时，超时时抛出 OperationTimeout

async def with_timeout(

    fn: Callable[[], Awaitable[T]],

    timeout: float,

    *,

    operation: str = "operation",

) -> T:

    try:

        return await asyncio.wait_for(fn(), timeout=timeout)  # 等待协程完成

    except asyncio.TimeoutError as exc:

        raise OperationTimeout(operation, timeout) from exc  # 转换为治理层超时异常

