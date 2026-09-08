"""鉴权服务：解析 JWT 并构造 RequestContext."""





import uuid  # 导入 UUID



from app.config import settings  # 导入全局配置

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.audit import AuditLogger  # 导入审计日志

from app.infra.security.exceptions import AuthenticationError  # 导入认证异常

from app.infra.security.jwt import JWTService  # 导入 JWT 服务





# 鉴权服务：dev 模式无 token 降级，strict 模式强制 JWT

class AuthService:

    """解析 Bearer / Query Token 并构造 RequestContext."""



    def __init__(self, jwt: JWTService, audit: AuditLogger) -> None:

        self.jwt = jwt  # JWT 服务

        self.audit = audit  # 审计日志

        self.mode = settings.auth_mode  # 运行模式：dev | strict



    # 解析 Authorization: Bearer <token> 头

    def resolve_bearer(self, authorization: str | None) -> RequestContext:

        token = self._extract_bearer(authorization)  # 提取 token

        return self.resolve_token(token)  # 统一解析



    # 解析原始 token 字符串（HTTP / WebSocket 共用）

    def resolve_token(self, token: str | None) -> RequestContext:

        if not token:  # 无 token

            if self.mode == "dev":  # 开发模式降级

                ctx = self._dev_context()  # 默认匿名上下文

                self.audit.log("auth.dev_fallback", ctx)  # 审计降级

                return ctx

            self.audit.log("auth.missing_token", tenant_id="", user_id="")  # 审计缺失

            raise AuthenticationError("缺少访问令牌")  # 严格模式拒绝



        try:

            payload = self.jwt.decode(token)  # 验签解码

        except AuthenticationError:

            self.audit.log("auth.invalid_token")  # 审计无效 token

            raise



        ctx = RequestContext(

            trace_id=uuid.uuid4().hex[:16],  # 每个认证请求生成 trace_id

            tenant_id=payload.tenant_id,

            user_id=payload.sub,  # user_id 取自 JWT sub

            roles=payload.roles,

        )

        self.audit.log("auth.success", ctx)  # 审计成功

        return ctx



    # 开发模式默认上下文

    @staticmethod

    def _dev_context() -> RequestContext:

        return RequestContext(

            tenant_id=settings.default_tenant_id,

            user_id=settings.default_user_id,

        )



    # 从 Authorization 头提取 Bearer token

    @staticmethod

    def _extract_bearer(authorization: str | None) -> str | None:

        if not authorization:  # 无头

            return None

        parts = authorization.split(" ", 1)  # 拆分 scheme 与 token

        if len(parts) != 2 or parts[0].lower() != "bearer":  # 非 Bearer 格式

            return None

        return parts[1].strip() or None  # 返回 token 或 None

