"""领域层 - 关税/物流规则（简化）."""



from dataclasses import dataclass  # 导入数据类装饰器

from typing import Any  # 导入泛型





# 不可变关税策略值对象

@dataclass(frozen=True)

class TariffPolicy:

    country: str  # 目标国家代码

    category: str  # 商品分类

    duty_rate: float  # 关税/税率（小数形式）

    note: str = ""  # 策略说明备注



    # 按国家与分类查找关税策略，未命中则返回默认税率

    @staticmethod

    def lookup(country: str, category: str) -> "TariffPolicy":

        key = (country.upper(), category)

        if key in _POLICIES:

            data = _POLICIES[key]

            return TariffPolicy(country.upper(), category, data["duty_rate"], data.get("note", ""))

        return TariffPolicy(country.upper(), category, _DEFAULT_RATE, _DEFAULT_NOTE)



    # 按策略计算关税金额

    def calculate_duty(self, subtotal: float) -> float:

        return round(subtotal * self.duty_rate, 4)  # 小计乘以税率





_POLICIES: dict[tuple[str, str], dict[str, Any]] = {}  # 行业包注入的关税表

_DEFAULT_RATE: float = 0.10  # 默认税率

_DEFAULT_NOTE: str = "默认税率"  # 默认说明





# 从行业配置包加载关税策略（composition 启动时调用）

def configure_tariff(policies: dict[tuple[str, str], dict[str, Any]], *, default_rate: float = 0.10, default_note: str = "默认税率") -> None:

    global _POLICIES, _DEFAULT_RATE, _DEFAULT_NOTE

    _POLICIES = policies

    _DEFAULT_RATE = default_rate

    _DEFAULT_NOTE = default_note


