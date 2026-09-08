"""领域层 - 购物车."""





from dataclasses import dataclass, field  # 导入数据类工具

from datetime import datetime, timezone  # 导入时间



from app.contexts.advisory.domain.product import Money  # 导入金额值对象





# 购物车明细行

@dataclass

class CartLine:

    sku_id: str  # SKU 标识

    product_id: str  # 商品 ID

    title: str  # 商品标题

    unit_price: float  # 单价

    currency: str  # 币种

    quantity: int = 1  # 数量



    # 行小计

    @property

    def line_total(self) -> float:

        return round(self.unit_price * self.quantity, 4)



    # 序列化

    def to_dict(self) -> dict:

        return {

            "sku_id": self.sku_id,

            "product_id": self.product_id,

            "title": self.title,

            "unit_price": self.unit_price,

            "currency": self.currency,

            "quantity": self.quantity,

            "line_total": self.line_total,

        }



    # 反序列化

    @classmethod

    def from_dict(cls, data: dict) -> "CartLine":

        return cls(

            sku_id=str(data.get("sku_id", "")),

            product_id=str(data.get("product_id", "")),

            title=str(data.get("title", "")),

            unit_price=float(data.get("unit_price", 0)),

            currency=str(data.get("currency", "CNY")),

            quantity=int(data.get("quantity", 1)),

        )





# 用户购物车聚合

@dataclass

class Cart:

    user_id: str  # 所属用户

    lines: list[CartLine] = field(default_factory=list)  # 购物车行

    updated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())  # 更新时间



    # 购物车商品件数

    @property

    def item_count(self) -> int:

        return sum(line.quantity for line in self.lines)



    # 购物车小计（同币种累加）

    @property

    def subtotal(self) -> float:

        return round(sum(line.line_total for line in self.lines), 4)



    # 添加或累加 SKU

    def add_line(self, line: CartLine) -> None:

        for existing in self.lines:  # 查找已有 SKU

            if existing.sku_id == line.sku_id:  # 命中则累加数量

                existing.quantity += line.quantity

                self.updated_at = datetime.now(timezone.utc).isoformat()

                return

        self.lines.append(line)  # 新 SKU 直接追加

        self.updated_at = datetime.now(timezone.utc).isoformat()



    # 清空购物车

    def clear(self) -> None:

        self.lines.clear()

        self.updated_at = datetime.now(timezone.utc).isoformat()



    # 序列化

    def to_dict(self) -> dict:

        return {

            "user_id": self.user_id,

            "lines": [line.to_dict() for line in self.lines],

            "item_count": self.item_count,

            "subtotal": self.subtotal,

            "updated_at": self.updated_at,

        }

