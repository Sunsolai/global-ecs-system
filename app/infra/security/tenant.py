"""租户隔离校验."""





from app.contexts.advisory.domain.ports import SessionRepository  # 导入会话仓储端口

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.exceptions import AuthorizationError, TenantIsolationError  # 导入安全异常





# 租户隔离守卫：防止跨租户读写资源

class TenantGuard:

    """校验请求上下文与资源租户一致."""



    # 断言资源租户与请求租户相同

    @staticmethod

    def assert_same_tenant(ctx: RequestContext, resource_tenant_id: str) -> None:

        if ctx.tenant_id != resource_tenant_id:  # 租户不一致

            raise TenantIsolationError(resource_tenant_id, ctx.tenant_id)  # 拒绝访问



    # 断言 WebSocket 可接入指定会话：同租户且（未持久化或归属当前用户）

    @staticmethod

    async def assert_session_access(ctx: RequestContext, repo: SessionRepository, session_id: str) -> None:

        owner = await repo.get_session_owner(ctx.tenant_id, session_id)  # 查询会话归属用户

        if owner is None:  # 会话尚未持久化，允许新建

            return

        if owner != ctx.user_id:  # 已持久化会话须归属当前用户

            raise AuthorizationError("无权访问该会话")

