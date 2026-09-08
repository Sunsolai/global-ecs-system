"""安全与鉴权模块."""





from app.infra.security.audit import AuditEvent, AuditLogger  # 导出审计

from app.infra.security.auth import AuthService  # 导出鉴权服务

from app.infra.security.dependencies import get_auth_context, get_ws_auth_context  # 导出依赖

from app.infra.security.exceptions import (  # 导出异常

    AuthenticationError,

    AuthorizationError,

    SecurityError,

    TenantIsolationError,

)

from app.infra.security.jwt import JWTService, TokenPayload  # 导出 JWT

from app.infra.security.rbac import check_roles, require_roles  # 导出 RBAC

from app.infra.security.tenant import TenantGuard  # 导出租户守卫





__all__ = [

    "AuditEvent",

    "AuditLogger",

    "AuthService",

    "AuthenticationError",

    "AuthorizationError",

    "JWTService",

    "SecurityError",

    "TenantGuard",

    "TenantIsolationError",

    "TokenPayload",

    "check_roles",

    "get_auth_context",

    "get_ws_auth_context",

    "require_roles",

]

