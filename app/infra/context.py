"""平台内核 - 请求上下文与跨层传递."""



import uuid  # 导入 UUID 生成模块

from contextlib import contextmanager  # 导入同步上下文管理器装饰器

from contextvars import ContextVar, Token  # 导入上下文变量与重置令牌

from dataclasses import dataclass, field, replace  # 导入数据类工具

from typing import Iterator  # 导入迭代器类型注解





# 贯穿全链路的请求上下文：携带租户、身份、追踪与本地化信息

@dataclass(frozen=True)

class RequestContext:

    """贯穿全链路的请求上下文：携带租户、身份、追踪与本地化信息."""



    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])  # 全链路追踪 ID，串联日志与指标

    tenant_id: str = "default"  # 租户标识，多租户数据隔离的分区键

    user_id: str = "default"  # 用户标识，鉴权启用后由 JWT 的 sub 解析

    session_id: str = ""  # 会话标识，关联多轮对话与 AGUI 推送

    roles: tuple[str, ...] = ()  # 用户角色集合，供 RBAC 权限判定

    locale: str = "zh-CN"  # 语言区域，决定回复语言与文案模板

    currency: str = "CNY"  # 结算币种，决定商品价格的换算目标

    shipping_country: str = "CN"  # 收货国家，决定关税规则与运费模板



    # 判定当前上下文是否具备指定角色

    def has_role(self, role: str) -> bool:

        return role in self.roles  # 角色存在于集合中即通过



    # 派生覆盖部分字段的新上下文（不可变对象的安全更新方式）

    def derive(self, **overrides) -> "RequestContext":

        return replace(self, **overrides)  # 基于当前实例替换指定字段





_current: ContextVar[RequestContext | None] = ContextVar("globex_request_context", default=None)  # 当前协程绑定的请求上下文





# 读取当前请求上下文，未绑定时回退为默认匿名上下文

def current_context() -> RequestContext:

    return _current.get() or RequestContext()  # 取上下文变量，缺省时新建默认实例





# 绑定请求上下文并返回重置令牌，调用方负责后续 reset

def bind_context(ctx: RequestContext) -> Token:

    return _current.set(ctx)  # 写入上下文变量并返回令牌





# 释放先前绑定的请求上下文

def reset_context(token: Token) -> None:

    _current.reset(token)  # 依据令牌还原上下文变量





# 在 with 块内临时绑定请求上下文，退出时自动还原

@contextmanager

def use_context(ctx: RequestContext) -> Iterator[RequestContext]:

    token = _current.set(ctx)  # 绑定上下文并记录令牌

    try:

        yield ctx  # 将上下文交给调用方使用

    finally:

        _current.reset(token)  # 无论是否异常都还原上下文
