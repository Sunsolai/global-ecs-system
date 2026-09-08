"""RBAC 角色校验."""





from collections.abc import Callable  # 导入可调用类型

from typing import Any  # 导入类型注解



from fastapi import Depends  # 导入 FastAPI 依赖



from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.dependencies import get_auth_context  # 导入鉴权上下文依赖

from app.infra.security.exceptions import AuthorizationError  # 导入授权异常





# 校验上下文是否具备所需角色（any_of=True 表示满足任一即可）

def check_roles(ctx: RequestContext, *required: str, any_of: bool = True) -> None:

    if not required:  # 无要求则放行

        return

    if any_of:  # 任一角色匹配

        if any(ctx.has_role(role) for role in required):

            return

    elif all(ctx.has_role(role) for role in required):  # 全部角色匹配

        return

    raise AuthorizationError(f"缺少所需角色：{', '.join(required)}")  # 拒绝访问





# 工厂：生成要求指定角色的 FastAPI 依赖

def require_roles(*roles: str, any_of: bool = True) -> Callable[..., RequestContext]:

    async def _dependency(ctx: RequestContext = Depends(get_auth_context)) -> RequestContext:

        check_roles(ctx, *roles, any_of=any_of)  # 校验角色

        return ctx  # 返回已通过校验的上下文

    return _dependency

