"""领域层 - 多币种汇率换算."""





from app.contexts.advisory.domain.product import Money  # 导入金额值对象





# 基准汇率表：以 CNY 为基准的近似汇率（企业级可替换为外部 API）

_EXCHANGE_RATES: dict[str, float] = {

    "CNY": 1.0,

    "USD": 0.14,

    "EUR": 0.13,

    "GBP": 0.11,

    "JPY": 21.0,

    "SGD": 0.19,

}





# 将金额从源币种换算为目标币种

def convert_money(money: Money, target_currency: str) -> Money:

    if money.currency == target_currency:  # 同币种无需换算

        return money

    src_rate = _EXCHANGE_RATES.get(money.currency)  # 源币种汇率

    dst_rate = _EXCHANGE_RATES.get(target_currency)  # 目标币种汇率

    if src_rate is None or dst_rate is None:  # 未知币种

        raise ValueError(f"unsupported currency pair: {money.currency} -> {target_currency}")

    cny_amount = money.amount / src_rate if src_rate else money.amount  # 先归一化到 CNY

    converted = round(cny_amount * dst_rate, 4)  # 再换算到目标币种

    return Money(converted, target_currency)  # 返回新金额对象



# 导出全部支持的币种列表

def supported_currencies() -> list[str]:

    return sorted(_EXCHANGE_RATES.keys())

