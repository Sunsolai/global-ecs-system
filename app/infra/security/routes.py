"""鉴权相关 HTTP 路由（开发令牌签发）."""





from fastapi import APIRouter, Depends, HTTPException  # 导入路由与异常

from pydantic import BaseModel, Field  # 导入 Pydantic 模型



from app.composition import Container, get_container  # 导入依赖容器

from app.config import settings  # 导入全局配置





router = APIRouter(prefix="/auth", tags=["security"])  # 鉴权路由器





# 开发令牌签发请求体

class DevTokenRequest(BaseModel):

    user_id: str = Field(default="default", description="用户 ID，写入 JWT sub")

    tenant_id: str = Field(default="default", description="租户 ID")

    roles: list[str] = Field(default_factory=list, description="角色列表")





# 开发令牌签发响应体

class DevTokenResponse(BaseModel):

    access_token: str  # JWT 访问令牌

    token_type: str = "bearer"  # 令牌类型





# 开发模式签发测试用 JWT（strict 模式下禁用）

@router.post("/token", response_model=DevTokenResponse)

async def issue_dev_token(req: DevTokenRequest, container: Container = Depends(get_container)):

    if settings.auth_mode != "dev":  # 非开发模式禁止签发

        raise HTTPException(status_code=403, detail="仅 dev 模式允许签发测试令牌")

    token = container.jwt.encode(

        user_id=req.user_id,

        tenant_id=req.tenant_id,

        roles=tuple(req.roles),

    )

    container.audit.log(

        "auth.token_issued",

        tenant_id=req.tenant_id,

        user_id=req.user_id,

        roles=req.roles,

    )

    return DevTokenResponse(access_token=token)  # 返回令牌

