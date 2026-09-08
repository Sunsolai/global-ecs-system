"""领域层 - 订单状态机（含跨境费用明细）."""





from dataclasses import dataclass, field  # 导入数据类及字段工厂

from datetime import datetime, timezone  # 导入日期时间与 UTC 时区

from enum import Enum  # 导入枚举基类



from app.contexts.advisory.domain.address import ShippingAddress  # 导入收货地址

from app.contexts.advisory.domain.order_line import OrderLine  # 导入订单明细行





# 订单状态枚举

class OrderStatus(str, Enum):

    CREATED = "created"  # 已创建

    PAID = "paid"  # 已支付

    SHIPPED = "shipped"  # 已发货

    DELIVERED = "delivered"  # 已送达

    CANCELLED = "cancelled"  # 已取消





# 合法状态转换表：当前状态 -> 允许的目标状态集合

VALID_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {

    OrderStatus.CREATED: {OrderStatus.PAID, OrderStatus.CANCELLED},  # 创建后可支付或取消

    OrderStatus.PAID: {OrderStatus.SHIPPED, OrderStatus.CANCELLED},  # 支付后可发货或取消

    OrderStatus.SHIPPED: {OrderStatus.DELIVERED},  # 发货后仅可标记送达

    OrderStatus.DELIVERED: set(),  # 送达后不可再转换

    OrderStatus.CANCELLED: set(),  # 取消后不可再转换

}





# 订单领域实体（含明细行、关税、运费与幂等键）

@dataclass

class Order:

    id: str  # 订单唯一标识

    user_id: str  # 下单用户 ID

    product_id: str  # 主商品 ID（兼容旧字段）

    product_title: str  # 主商品标题快照（兼容旧字段）

    amount: float  # 订单应付总额（兼容旧字段，等于 total）

    currency: str = "CNY"  # 货币代码，默认人民币

    status: OrderStatus = OrderStatus.CREATED  # 当前状态，默认已创建

    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 创建时间 UTC ISO 格式

    lines: list[OrderLine] = field(default_factory=list)  # 订单明细行

    shipping_address: ShippingAddress | None = None  # 收货地址

    subtotal: float = 0.0  # 商品小计

    tariff_amount: float = 0.0  # 关税/税费

    shipping_amount: float = 0.0  # 运费

    total: float = 0.0  # 应付总额

    idempotency_key: str | None = None  # 下单幂等键

    customs_status: str = "pending"  # 清关状态：pending / cleared / held

    logistics_status: str = "pending"  # 物流状态：pending / shipped / in_transit / delivered

    tariff_note: str = ""  # 关税策略说明



    # 执行状态转换，非法转换抛出 ValueError

    def transition(self, target: OrderStatus) -> None:

        allowed = VALID_TRANSITIONS.get(self.status, set())  # 获取当前状态允许的下一状态

        if target not in allowed:  # 目标状态不在允许集合中

            raise ValueError(f"cannot transition {self.status} -> {target}")  # 抛出非法转换异常

        self.status = target  # 更新订单状态



    # 序列化为字典，便于持久化与 API 返回

    def to_dict(self) -> dict:

        return {

            "id": self.id,  # 订单 ID

            "user_id": self.user_id,  # 用户 ID

            "product_id": self.product_id,  # 主商品 ID

            "product_title": self.product_title,  # 主商品标题

            "amount": self.amount or self.total,  # 兼容旧字段

            "currency": self.currency,  # 货币

            "status": self.status.value,  # 状态字符串值

            "created_at": self.created_at,  # 创建时间

            "lines": [line.to_dict() for line in self.lines],  # 明细行

            "shipping_address": self.shipping_address.to_dict() if self.shipping_address else None,  # 地址

            "subtotal": self.subtotal,  # 小计

            "tariff_amount": self.tariff_amount,  # 关税

            "shipping_amount": self.shipping_amount,  # 运费

            "total": self.total or self.amount,  # 总额

            "idempotency_key": self.idempotency_key,  # 幂等键

            "customs_status": self.customs_status,  # 清关

            "logistics_status": self.logistics_status,  # 物流

            "tariff_note": self.tariff_note,  # 关税说明

        }

