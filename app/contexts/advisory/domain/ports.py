"""商品咨询上下文 - 领域出站端口（依赖倒置：应用层只依赖此处抽象）."""



from typing import Protocol, runtime_checkable  # 导入协议类型与运行时检查装饰器



from app.contexts.advisory.domain.order import Order  # 导入订单实体

from app.contexts.advisory.domain.preference import UserPreference  # 导入用户偏好实体





# 用户偏好仓储端口：按租户与用户维度读写长期偏好

@runtime_checkable

class PreferenceRepository(Protocol):

    """用户偏好仓储端口：按租户与用户维度读写长期偏好."""



    # 加载指定租户下某用户的偏好，不存在时返回空偏好对象

    async def load_preference(self, tenant_id: str, user_id: str) -> UserPreference: ...



    # 保存或更新指定租户下的用户偏好

    async def save_preference(self, tenant_id: str, pref: UserPreference) -> None: ...





# 订单仓储端口：按租户隔离的订单读写

@runtime_checkable

class OrderRepository(Protocol):

    """订单仓储端口：按租户隔离的订单读写."""



    # 保存或更新订单

    async def save_order(self, tenant_id: str, order: Order) -> None: ...



    # 列出指定租户下某用户的全部订单

    async def list_orders(self, tenant_id: str, user_id: str) -> list[Order]: ...



    # 按幂等键查找订单，用于防重复下单

    async def find_by_idempotency_key(self, tenant_id: str, idempotency_key: str) -> Order | None: ...





# 购物车仓储端口

@runtime_checkable

class CartRepository(Protocol):

    """购物车仓储端口：按租户与用户读写购物车."""



    # 加载购物车，不存在时返回空购物车

    async def load_cart(self, tenant_id: str, user_id: str) -> "Cart": ...



    # 保存购物车

    async def save_cart(self, tenant_id: str, cart: "Cart") -> None: ...





# 商品目录端口：SKU 查询与库存操作

@runtime_checkable

class ProductCatalogPort(Protocol):

    """商品目录端口：SKU 与库存."""



    # 获取商品默认 SKU

    def default_sku(self, product_id: str) -> "Sku | None": ...



    # 预留库存

    def reserve_stock(self, sku_id: str, quantity: int) -> bool: ...



    # 释放库存

    def release_stock(self, sku_id: str, quantity: int) -> None: ...





# 延迟导入避免循环引用

from app.contexts.advisory.domain.cart import Cart  # noqa: E402

from app.contexts.advisory.domain.product import Sku  # noqa: E402





# 会话仓储端口：多轮对话的持久化与恢复

@runtime_checkable

class SessionRepository(Protocol):

    """会话仓储端口：多轮对话的持久化与恢复."""



    # 保存会话消息与压缩摘要

    async def save_session(

        self,

        tenant_id: str,

        session_id: str,

        user_id: str,

        messages: list[dict[str, str]],

        summary: str,

    ) -> None: ...



    # 加载会话消息与摘要，不存在时返回 None（支撑重启后会话恢复）

    async def load_session(self, tenant_id: str, session_id: str) -> tuple[list[dict[str, str]], str] | None: ...



    # 查询会话归属用户 ID，不存在时返回 None

    async def get_session_owner(self, tenant_id: str, session_id: str) -> str | None: ...





# 商品检索引擎端口：屏蔽混合检索的具体实现

@runtime_checkable

class ProductSearchEngine(Protocol):

    """商品检索引擎端口：屏蔽混合检索的具体实现."""



    # 混合检索：语义 + 全文 + 标签加权排序

    def search(

        self,

        *,

        query: str,

        user_profile: str = "",

        max_price: float | None = None,

        avoid_materials: list[str] | None = None,

        required_tags: list[str] | None = None,

        category: str | None = None,

        platform: str | None = None,

        limit: int = 5,

    ) -> list[dict]: ...



    # 向量编码不可用时的关键词降级检索

    def keyword_fallback(self, query: str, limit: int = 5) -> list[dict]: ...
