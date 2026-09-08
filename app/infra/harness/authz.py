"""Harness 评测 RBAC 依赖."""

from collections.abc import Callable

from fastapi import Depends

from app.config import settings
from app.infra.context import RequestContext
from app.infra.security.dependencies import get_auth_context
from app.infra.security.rbac import check_roles


def require_eval_permission(*, admin: bool = False) -> Callable[..., RequestContext]:
    """dev 模式降级；strict 模式要求 eval:run 或 eval:admin."""

    async def _dependency(ctx: RequestContext = Depends(get_auth_context)) -> RequestContext:
        if settings.auth_mode == "dev":
            return ctx
        if admin:
            check_roles(ctx, "eval:admin", any_of=False)
        else:
            check_roles(ctx, "eval:run", "eval:admin", any_of=True)
        return ctx

    return _dependency
