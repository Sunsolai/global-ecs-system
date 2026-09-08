"""工程治理模块：限流、重试、熔断、超时与租户配额."""





from app.infra.governance.circuit_breaker import CircuitBreaker, CircuitState  # 导出熔断器

from app.infra.governance.exceptions import (  # 导出治理异常

    CircuitOpenError,

    GovernanceError,

    OperationTimeout,

    QuotaExceeded,

    RateLimitExceeded,

)

from app.infra.governance.hub import GovernanceHub  # 导出治理门面

from app.infra.governance.quota import TenantQuotaManager  # 导出配额管理

from app.infra.governance.rate_limiter import MultiRateLimiter, RateLimitDimension, SlidingWindowLimiter  # 导出限流

from app.infra.governance.retry import is_retryable, retry_async  # 导出重试

from app.infra.governance.timeout import with_timeout  # 导出超时封装





__all__ = [  # 公开 API 列表

    "CircuitBreaker",

    "CircuitOpenError",

    "CircuitState",

    "GovernanceError",

    "GovernanceHub",

    "MultiRateLimiter",

    "OperationTimeout",

    "QuotaExceeded",

    "RateLimitExceeded",

    "RateLimitDimension",

    "SlidingWindowLimiter",

    "TenantQuotaManager",

    "is_retryable",

    "retry_async",

    "with_timeout",

]

