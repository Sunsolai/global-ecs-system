"""JWT 签发与校验."""





import time  # 导入时间模块

from dataclasses import dataclass  # 导入数据类

from typing import Any  # 导入类型注解



import jwt  # 导入 PyJWT



from app.config import settings  # 导入全局配置

from app.infra.security.exceptions import AuthenticationError  # 导入认证异常





# 解码后的 JWT 载荷

@dataclass(frozen=True)

class TokenPayload:

    sub: str  # 用户 ID（JWT 标准 subject）

    tenant_id: str  # 租户 ID

    roles: tuple[str, ...]  # 角色集合





# JWT 服务：签发与校验访问令牌

class JWTService:

    """基于 HS256 的 JWT 签发与校验."""



    def __init__(self) -> None:

        self.secret = settings.jwt_secret  # 签名密钥

        self.algorithm = settings.jwt_algorithm  # 签名算法

        self.expire_minutes = settings.jwt_expire_minutes  # 过期分钟数



    # 签发访问令牌

    def encode(self, *, user_id: str, tenant_id: str, roles: tuple[str, ...] = ()) -> str:

        now = int(time.time())  # 当前 Unix 秒

        payload = {

            "sub": user_id,  # 用户标识

            "tenant_id": tenant_id,  # 租户标识

            "roles": list(roles),  # 角色列表

            "iat": now,  # 签发时间

            "exp": now + self.expire_minutes * 60,  # 过期时间

        }

        return jwt.encode(payload, self.secret, algorithm=self.algorithm)  # 签名返回



    # 校验并解码访问令牌

    def decode(self, token: str) -> TokenPayload:

        try:

            data: dict[str, Any] = jwt.decode(token, self.secret, algorithms=[self.algorithm])  # 验签解码

        except jwt.ExpiredSignatureError as exc:

            raise AuthenticationError("令牌已过期") from exc

        except jwt.InvalidTokenError as exc:

            raise AuthenticationError("令牌无效") from exc



        sub = str(data.get("sub") or "")  # 读取 subject

        if not sub:  # sub 必填

            raise AuthenticationError("令牌缺少 sub 声明")



        tenant_id = str(data.get("tenant_id") or settings.default_tenant_id)  # 租户缺省回退

        roles_raw = data.get("roles") or []  # 角色列表

        roles = tuple(str(r) for r in roles_raw) if isinstance(roles_raw, list) else ()  # 规范化

        return TokenPayload(sub=sub, tenant_id=tenant_id, roles=roles)  # 返回载荷对象

