"""FastAPI 鉴权依赖注入."""





from typing import Annotated  # 导入类型注解



from fastapi import Header, Query, WebSocket  # 导入 FastAPI 类型

from fastapi import HTTPException  # 导入 HTTP 异常



from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.exceptions import AuthenticationError, AuthorizationError, SecurityError, TenantIsolationError  # 导入安全异常





# 将安全异常映射为 HTTP 响应

def _raise_http(exc: SecurityError) -> None:

    if isinstance(exc, AuthenticationError):

        raise HTTPException(status_code=401, detail=str(exc)) from exc

    if isinstance(exc, (AuthorizationError, TenantIsolationError)):

        raise HTTPException(status_code=403, detail=str(exc)) from exc

    raise HTTPException(status_code=403, detail=str(exc)) from exc





# HTTP 请求鉴权依赖：从 Authorization 头解析 RequestContext

async def get_auth_context(

    authorization: Annotated[str | None, Header()] = None,

    x_locale: Annotated[str | None, Header(alias="X-Locale")] = None,

    x_currency: Annotated[str | None, Header(alias="X-Currency")] = None,

    x_shipping_country: Annotated[str | None, Header(alias="X-Shipping-Country")] = None,

) -> RequestContext:

    from app.composition import get_container  # 延迟导入避免与 composition 循环依赖

    try:

        ctx = get_container().auth.resolve_bearer(authorization)  # 解析 Bearer

        overrides: dict[str, str] = {}

        if x_locale:

            overrides["locale"] = x_locale

        if x_currency:

            overrides["currency"] = x_currency.upper()

        if x_shipping_country:

            overrides["shipping_country"] = x_shipping_country.upper()

        return ctx.derive(**overrides) if overrides else ctx

    except SecurityError as exc:

        _raise_http(exc)  # 映射为 HTTP 错误

    raise RuntimeError("unreachable")  # 类型收窄占位





# WebSocket 鉴权依赖：从 query token 参数解析 RequestContext

async def get_ws_auth_context(

    ws: WebSocket,

    token: Annotated[str | None, Query()] = None,

) -> RequestContext:

    from app.composition import get_container  # 延迟导入避免循环依赖

    header_token = ws.headers.get("Authorization")  # 也支持 Authorization 头

    raw = token or get_container().auth._extract_bearer(header_token)  # 优先 query

    try:

        return get_container().auth.resolve_token(raw)  # 解析 token

    except SecurityError as exc:

        _raise_http(exc)

    raise RuntimeError("unreachable")

