"""安全与鉴权异常定义."""





# 安全层基础异常

class SecurityError(Exception):

    """安全与鉴权层基础异常."""





# 身份认证失败（令牌缺失、过期或无效）

class AuthenticationError(SecurityError):

    """身份认证失败."""





# 授权不足（角色或权限不满足）

class AuthorizationError(SecurityError):

    """授权不足."""





# 跨租户访问被拒绝

class TenantIsolationError(SecurityError):

    """租户隔离校验失败."""



    def __init__(self, expected: str, actual: str) -> None:

        self.expected = expected  # 资源所属租户

        self.actual = actual  # 请求方租户

        super().__init__(f"租户隔离拒绝：资源租户={expected}，请求租户={actual}")

