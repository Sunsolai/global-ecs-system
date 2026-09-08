"""领域层 - 订单明细行."""





from dataclasses import dataclass  # 导入数据类装饰器




# 订单明细行：一个 SKU 的数量与单价快照

@dataclass

class OrderLine:

    sku_id: str  # SKU 标识

    product_id: str  # 商品 ID

    title: str  # 商品标题快照

    quantity: int  # 购买数量

    unit_price: float  # 成交单价

    currency: str = "CNY"  # 结算币种



    # 行小计

    @property

    def line_total(self) -> float:

        return round(self.unit_price * self.quantity, 4)  # 单价乘数量



    # 序列化为字典

    def to_dict(self) -> dict:

        return {

            "sku_id": self.sku_id,

            "product_id": self.product_id,

            "title": self.title,

            "quantity": self.quantity,

            "unit_price": self.unit_price,

            "currency": self.currency,

            "line_total": self.line_total,

        }



    # 从字典还原

    @classmethod

    def from_dict(cls, data: dict) -> "OrderLine":

        return cls(

            sku_id=str(data.get("sku_id", "")),

            product_id=str(data.get("product_id", "")),

            title=str(data.get("title", "")),

            quantity=int(data.get("quantity", 1)),

            unit_price=float(data.get("unit_price", 0)),

            currency=str(data.get("currency", "CNY")),

        )

