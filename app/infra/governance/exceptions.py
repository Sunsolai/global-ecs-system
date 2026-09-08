"""工程治理异常定义."""





# 治理层基础异常，便于调用方统一捕获

class GovernanceError(Exception):

    """工程治理层基础异常."""





# 限流触发时抛出，携带触发的维度标识

class RateLimitExceeded(GovernanceError):

    """请求超出限流配额."""



    def __init__(self, dimension: str, retry_after: float | None = None) -> None:

        self.dimension = dimension  # 触发限流的维度：global / tenant / user

        self.retry_after = retry_after  # 建议等待秒数，None 表示立即拒绝

        super().__init__(f"限流触发（维度={dimension}）")  # 构造可读错误信息





# 熔断器处于开启或半开探测配额耗尽时抛出

class CircuitOpenError(GovernanceError):

    """熔断器拒绝调用."""



    def __init__(self, state: str) -> None:

        self.state = state  # 当前熔断状态：open / half_open

        super().__init__(f"熔断器拒绝调用（状态={state}）")  # 构造可读错误信息





# 租户日配额耗尽时抛出

class QuotaExceeded(GovernanceError):

    """租户配额已耗尽."""



    def __init__(self, tenant_id: str, quota: int) -> None:

        self.tenant_id = tenant_id  # 触发的租户 ID

        self.quota = quota  # 配额上限

        super().__init__(f"租户 {tenant_id} 日调用配额已耗尽（上限={quota}）")  # 构造可读错误信息





# 操作超时时抛出

class OperationTimeout(GovernanceError):

    """操作执行超时."""



    def __init__(self, operation: str, timeout: float) -> None:

        self.operation = operation  # 超时操作名称

        self.timeout = timeout  # 超时阈值秒数

        super().__init__(f"{operation} 执行超时（>{timeout}s）")  # 构造可读错误信息

