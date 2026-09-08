"""行业种子数据读取 - 供 dataplatform / finetune / videoclip mock 使用."""



from typing import Any  # 导入泛型





# 从行业包读取种子数据，缺省时返回内置兜底

def get_seed_data() -> dict[str, Any]:

    try:

        from app.infra.industry import get_active_industry

        return get_active_industry().seed_data

    except RuntimeError:

        return _FALLBACK_SEED





# 对话模板列表

def dialogue_templates() -> list[dict[str, str]]:

    return list(get_seed_data().get("dialogues", _FALLBACK_SEED["dialogues"]))





# 商品模板列表

def product_templates() -> list[dict[str, Any]]:

    return list(get_seed_data().get("products", _FALLBACK_SEED["products"]))





# 微调样本列表

def finetune_samples() -> list[dict[str, str]]:

    return list(get_seed_data().get("finetune_samples", _FALLBACK_SEED["finetune_samples"]))





# 视频切片 mock 转写与亮点

def videoclip_seed() -> dict[str, Any]:

    return dict(get_seed_data().get("videoclip", _FALLBACK_SEED["videoclip"]))





# 进程未加载行业包时的最小兜底

_FALLBACK_SEED: dict[str, Any] = {

    "dialogues": [{"role": "customer", "text": "有什么推荐？"}, {"role": "agent", "text": "请告诉我您的预算和需求。"}],

    "products": [{"title": "示例商品", "category": "general", "price": 99.0, "tags": ["推荐"]}],

    "finetune_samples": [{"instruction": "推荐商品", "output": "根据预算为您推荐。"}],

    "videoclip": {

        "transcript": [{"start_sec": 0.0, "end_sec": 30.0, "text": "欢迎观看产品推荐"}],

        "highlights": [{"start_sec": 0.0, "end_sec": 30.0, "score": 0.8, "reason": "开场推荐"}],

    },

}
