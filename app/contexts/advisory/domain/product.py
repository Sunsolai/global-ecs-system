"""领域层 - 商品与金额."""



from dataclasses import dataclass, field  # 导入数据类及字段工厂





# 不可变金额值对象

@dataclass(frozen=True)

class Money:

    amount: float  # 金额数值

    currency: str = "CNY"  # 货币代码，默认人民币



    # 格式化为可读金额字符串

    def __str__(self) -> str:

        return f"{self.amount:.2f}{self.currency}"  # 保留两位小数并拼接货币





# SKU 库存单元实体

@dataclass

class Sku:

    id: str  # SKU 唯一标识

    product_id: str  # 所属商品 ID

    title: str  # SKU 标题

    price: Money  # SKU 价格

    platform: str  # 销售平台

    stock: int = 100  # 库存数量，默认 100





# 商品领域实体

@dataclass

class Product:

    id: str  # 商品唯一标识

    title: str  # 商品标题

    price: Money  # 商品价格

    category: str  # 商品分类

    materials: list[str] = field(default_factory=list)  # 材质列表

    tags: list[str] = field(default_factory=list)  # 标签列表

    description: str = ""  # 商品描述

    rating: float = 0.0  # 用户评分

    platform: str = "amazon"  # 销售平台，默认亚马逊



    # 从字典数据构造 Product 实例

    @classmethod

    def from_dict(cls, data: dict) -> "Product":

        return cls(

            id=data["id"],  # 读取商品 ID

            title=data["title"],  # 读取标题

            price=Money(data["price"], data.get("currency", "CNY")),  # 构造金额对象

            category=data.get("category", _default_product_category()),  # 读取分类，缺省取行业包默认值

            materials=data.get("materials", []),  # 读取材质列表

            tags=data.get("tags", []),  # 读取标签列表

            description=data.get("description", ""),  # 读取描述

            rating=data.get("rating", 0.0),  # 读取评分

            platform=data.get("platform", "amazon"),  # 读取平台

        )



    # 转换为前端商品卡片字典

    def to_card(self) -> dict:

        return {

            "id": self.id,  # 商品 ID

            "title": self.title,  # 标题

            "price": self.price.amount,  # 价格数值

            "currency": self.price.currency,  # 货币代码

            "materials": self.materials,  # 材质

            "tags": self.tags,  # 标签

            "rating": self.rating,  # 评分

            "platform": self.platform,  # 平台

            "description": self.description,  # 描述

        }





# 读取行业包默认商品分类，未加载时回退 general

def _default_product_category() -> str:

    try:

        from app.infra.industry import get_active_industry  # 延迟导入

        return get_active_industry().default_category

    except RuntimeError:

        return "general"

