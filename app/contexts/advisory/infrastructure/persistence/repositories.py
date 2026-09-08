"""商品咨询上下文 - 按聚合划分的仓储实现（SQLAlchemy 异步）."""



from datetime import datetime, timezone  # 导入日期时间与 UTC 时区



from sqlalchemy import select  # 导入查询构造器



from app.contexts.advisory.domain.address import ShippingAddress  # 导入收货地址

from app.contexts.advisory.domain.cart import Cart, CartLine  # 导入购物车

from app.contexts.advisory.domain.order import Order, OrderStatus  # 导入订单实体与状态

from app.contexts.advisory.domain.order_line import OrderLine  # 导入订单明细

from app.contexts.advisory.domain.preference import UserPreference  # 导入用户偏好实体

from app.contexts.advisory.infrastructure.persistence.models import CartModel, OrderModel, PreferenceModel, SessionModel  # 导入 ORM 模型

from app.infra.persistence.engine import Database  # 导入数据库门面

from app.infra.persistence.uow import transactional_session  # 导入事务会话获取器





# 将 ISO 时间字符串解析为带时区的 datetime，解析失败时回退为当前时间

def _parse_iso(value: str) -> datetime:

    try:

        parsed = datetime.fromisoformat(value)  # 解析 ISO 8601 字符串

    except (TypeError, ValueError):

        return datetime.now(timezone.utc)  # 无法解析时使用当前时间兜底

    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)  # 补齐缺失的时区信息





# 将数据库中的 datetime 规范化为带时区的 ISO 字符串

def _to_iso(value: datetime | None) -> str:

    if value is None:  # 缺失时间时回退为当前时间

        return datetime.now(timezone.utc).isoformat()

    aware = value if value.tzinfo else value.replace(tzinfo=timezone.utc)  # SQLite 读回的时间可能无时区

    return aware.isoformat()  # 序列化为 ISO 字符串





# 用户偏好仓储：实现 PreferenceRepository 端口

class SqlPreferenceRepository:

    """用户偏好仓储：实现 PreferenceRepository 端口."""



    # 注入数据库门面

    def __init__(self, db: Database) -> None:

        self._db = db  # 保存数据库门面



    # 加载指定租户下某用户的偏好，不存在时返回空偏好对象

    async def load_preference(self, tenant_id: str, user_id: str) -> UserPreference:

        async with transactional_session(self._db) as session:  # 获取事务会话

            row = await session.get(PreferenceModel, {"tenant_id": tenant_id, "user_id": user_id})  # 按复合主键查询

        if row is None:  # 无记录时返回空偏好

            return UserPreference(user_id=user_id)

        return UserPreference(user_id=user_id, preferences=dict(row.data or {}))  # 复制字典避免外部修改污染 ORM 实例



    # 保存或更新指定租户下的用户偏好

    async def save_preference(self, tenant_id: str, pref: UserPreference) -> None:

        async with transactional_session(self._db) as session:  # 获取事务会话

            await session.merge(  # merge 在各方言下均可实现插入或更新语义

                PreferenceModel(tenant_id=tenant_id, user_id=pref.user_id, data=dict(pref.preferences))

            )





# 订单仓储：实现 OrderRepository 端口

class SqlOrderRepository:

    """订单仓储：实现 OrderRepository 端口."""



    # 注入数据库门面

    def __init__(self, db: Database) -> None:

        self._db = db  # 保存数据库门面



    # 保存或更新订单

    async def save_order(self, tenant_id: str, order: Order) -> None:

        async with transactional_session(self._db) as session:  # 获取事务会话

            await session.merge(  # 插入或更新订单记录

                OrderModel(

                    tenant_id=tenant_id,

                    id=order.id,

                    user_id=order.user_id,

                    product_id=order.product_id,

                    product_title=order.product_title,

                    amount=order.total or order.amount,

                    currency=order.currency,

                    status=order.status.value,

                    placed_at=_parse_iso(order.created_at),

                    lines=[line.to_dict() for line in order.lines],

                    shipping_address=order.shipping_address.to_dict() if order.shipping_address else None,

                    subtotal=order.subtotal,

                    tariff_amount=order.tariff_amount,

                    shipping_amount=order.shipping_amount,

                    total=order.total or order.amount,

                    idempotency_key=order.idempotency_key,

                    customs_status=order.customs_status,

                    logistics_status=order.logistics_status,

                    tariff_note=order.tariff_note,

                )

            )



    # 列出指定租户下某用户的全部订单，按下单时间倒序

    async def list_orders(self, tenant_id: str, user_id: str) -> list[Order]:

        stmt = (

            select(OrderModel)

            .where(OrderModel.tenant_id == tenant_id, OrderModel.user_id == user_id)  # 租户与用户双重过滤

            .order_by(OrderModel.placed_at.desc())  # 最新订单排在前面

        )

        async with transactional_session(self._db) as session:  # 获取事务会话

            rows = (await session.execute(stmt)).scalars().all()  # 执行查询并取实体列表

        return [self._to_entity(r) for r in rows]  # 映射为领域实体



    # 按幂等键查找订单

    async def find_by_idempotency_key(self, tenant_id: str, idempotency_key: str) -> Order | None:

        stmt = select(OrderModel).where(

            OrderModel.tenant_id == tenant_id,

            OrderModel.idempotency_key == idempotency_key,

        )

        async with transactional_session(self._db) as session:

            row = (await session.execute(stmt)).scalar_one_or_none()

        return self._to_entity(row) if row else None



    # 将 ORM 行映射为订单领域实体

    @staticmethod

    def _to_entity(row: OrderModel) -> Order:

        lines = [OrderLine.from_dict(item) for item in (row.lines or [])]  # 解析明细行

        return Order(

            id=row.id,

            user_id=row.user_id,

            product_id=row.product_id,

            product_title=row.product_title,

            amount=float(row.amount),

            currency=row.currency,

            status=OrderStatus(row.status),

            created_at=_to_iso(row.placed_at),

            lines=lines,

            shipping_address=ShippingAddress.from_dict(row.shipping_address),

            subtotal=float(row.subtotal or 0),

            tariff_amount=float(row.tariff_amount or 0),

            shipping_amount=float(row.shipping_amount or 0),

            total=float(row.total or row.amount),

            idempotency_key=row.idempotency_key,

            customs_status=row.customs_status or "pending",

            logistics_status=row.logistics_status or "pending",

            tariff_note=row.tariff_note or "",

        )





# 购物车仓储：实现 CartRepository 端口

class SqlCartRepository:

    """购物车仓储：实现 CartRepository 端口."""



    def __init__(self, db: Database) -> None:

        self._db = db



    async def load_cart(self, tenant_id: str, user_id: str) -> Cart:

        async with transactional_session(self._db) as session:

            row = await session.get(CartModel, {"tenant_id": tenant_id, "user_id": user_id})

        if row is None:

            return Cart(user_id=user_id)

        lines = [CartLine.from_dict(item) for item in (row.lines or [])]

        cart = Cart(user_id=user_id, lines=lines)

        return cart



    async def save_cart(self, tenant_id: str, cart: Cart) -> None:

        async with transactional_session(self._db) as session:

            await session.merge(

                CartModel(

                    tenant_id=tenant_id,

                    user_id=cart.user_id,

                    lines=[line.to_dict() for line in cart.lines],

                )

            )





# 会话仓储：实现 SessionRepository 端口

class SqlSessionRepository:

    """会话仓储：实现 SessionRepository 端口."""



    # 注入数据库门面

    def __init__(self, db: Database) -> None:

        self._db = db  # 保存数据库门面



    # 保存会话消息与压缩摘要

    async def save_session(

        self,

        tenant_id: str,

        session_id: str,

        user_id: str,

        messages: list[dict[str, str]],

        summary: str,

    ) -> None:

        async with transactional_session(self._db) as session:  # 获取事务会话

            await session.merge(  # 插入或更新会话记录

                SessionModel(

                    tenant_id=tenant_id,

                    session_id=session_id,

                    user_id=user_id,

                    messages=list(messages),

                    summary=summary or "",

                )

            )



    # 加载会话消息与摘要，不存在时返回 None（支撑进程重启后的会话恢复）

    async def load_session(self, tenant_id: str, session_id: str) -> tuple[list[dict[str, str]], str] | None:

        async with transactional_session(self._db) as session:  # 获取事务会话

            row = await session.get(SessionModel, {"tenant_id": tenant_id, "session_id": session_id})  # 按复合主键查询

        if row is None:  # 无记录说明会话尚未持久化

            return None

        return list(row.messages or []), row.summary or ""  # 返回消息副本与摘要



    # 查询会话归属用户 ID，不存在时返回 None

    async def get_session_owner(self, tenant_id: str, session_id: str) -> str | None:

        async with transactional_session(self._db) as session:  # 获取事务会话

            row = await session.get(SessionModel, {"tenant_id": tenant_id, "session_id": session_id})  # 按复合主键查询

        if row is None:  # 无记录

            return None

        return row.user_id  # 返回归属用户
