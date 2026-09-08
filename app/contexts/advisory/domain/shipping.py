"""领域层 - 运费计算."""





from app.contexts.advisory.domain.product import Money  # 导入金额值对象





# 按目的地国家估算跨境运费（简化模板，可按重量扩展）

_SHIPPING_BASE: dict[str, float] = {

    "CN": 0.0,  # 国内免运

    "US": 45.0,

    "UK": 50.0,

    "SG": 35.0,

    "JP": 40.0,

    "DE": 55.0,

}





# 计算跨境运费

def calculate_shipping(*, country: str, item_count: int = 1, currency: str = "CNY") -> Money:

    base = _SHIPPING_BASE.get(country.upper(), 60.0)  # 默认国际运费

    extra = max(0, item_count - 1) * 8.0  # 每多一件加 8 元

    return Money(round(base + extra, 4), currency)  # 返回运费金额

