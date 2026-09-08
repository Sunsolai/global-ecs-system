"""行业配置包 - 加载、激活与全局读取."""

from app.infra.industry.intent_parser import IntentParser, active_intent_parser

from app.infra.industry.package import (

    IndustryPackage,

    get_active_industry,

    list_available_industries,

    load_industry,

    set_active_industry,

)

from app.infra.industry.seed_data import (

    dialogue_templates,

    finetune_samples,

    get_seed_data,

    product_templates,

    videoclip_seed,

)

__all__ = [

    "IndustryPackage",

    "load_industry",

    "set_active_industry",

    "get_active_industry",

    "list_available_industries",

    "IntentParser",

    "active_intent_parser",

    "get_seed_data",

    "dialogue_templates",

    "product_templates",

    "finetune_samples",

    "videoclip_seed",

]
