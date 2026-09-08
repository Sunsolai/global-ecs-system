"""行业意图解析器 - 从配置包规则解析路由与检索参数."""



import re  # 导入正则

from dataclasses import dataclass, field  # 导入数据类

from typing import Any  # 导入泛型





# 路由意图：fork / 并行 / 交易分派

@dataclass

class RoutingIntent:

    fork: bool = False  # 是否 fork 子 Agent

    parallel: bool = False  # 是否多平台并行

    agent: str = "search"  # 目标子 Agent

    reason: str = "none"  # fork 原因





# 检索意图：预算 / 材质 / 标签 / 分类

@dataclass

class SearchIntent:

    query: str = ""  # 检索关键词

    max_price: float | None = None  # 最高价格

    avoid_materials: list[str] = field(default_factory=list)  # 避开材质

    tags: list[str] = field(default_factory=list)  # 必需标签

    category: str | None = None  # 商品分类





# 行业感知的 NL 意图解析器

class IntentParser:

    # 注入行业 intent 规则与默认分类

    def __init__(self, rules: dict[str, Any], *, default_category: str = "general") -> None:

        self.rules = rules

        self.default_category = default_category



    # 解析 fork / 并行 / 交易路由意图

    def parse_routing(self, message: str) -> RoutingIntent:

        parallel_kw = self.rules.get("parallel_keywords", [])

        trade_kw = self.rules.get("trade_keywords", [])

        deep_kw = self.rules.get("deep_keywords", [])

        min_hits = int(self.rules.get("fork_parallel_min_hits", 2))

        lower = message.lower()

        parallel = sum(1 for k in parallel_kw if k.lower() in lower) >= min_hits

        trade = any(k in message for k in trade_kw)

        deep = any(k in message for k in deep_kw) and len(message) > 30

        fork = parallel or deep or trade

        reason = "parallel" if parallel else ("trade" if trade else ("deep_chain" if deep else "none"))

        return RoutingIntent(fork=fork, parallel=parallel, agent="trade" if trade else "search", reason=reason)



    # 解析商品检索参数（预算 / 材质 / 标签 / 分类）

    def parse_search(self, message: str) -> SearchIntent:

        intent = SearchIntent(query=message, category=self.default_category)

        m = re.search(r"(\d+)\s*元", message)

        if m:

            intent.max_price = float(m.group(1))

        for rule in self.rules.get("material_rules", []):

            trigger = rule.get("trigger", "")

            if trigger and trigger in message:

                intent.avoid_materials.extend(rule.get("avoid", []))

        synonyms = self.rules.get("tag_synonyms", {})

        for src, dst in synonyms.items():

            if src in message and dst not in intent.tags:

                intent.tags.append(dst)

        triggers = self.rules.get("category_triggers", {})

        for keyword, cat in triggers.items():

            if keyword in message:

                intent.category = cat

                break

        durable_kw = self.rules.get("durable_keywords", [])

        durable_tags = self.rules.get("durable_tags", [])

        if durable_tags and any(k in message for k in durable_kw):

            for tag in durable_tags:

                if tag not in intent.tags:

                    intent.tags.append(tag)

        return intent



    # 转为 main_agent 兼容的 dict

    def parse_routing_dict(self, message: str) -> dict:

        r = self.parse_routing(message)

        return {"fork": r.fork, "parallel": r.parallel, "agent": r.agent, "reason": r.reason}



    # 从行业 mock 规则 + NL 解析合并检索参数

    def build_search_args(self, message: str, mock_rules: dict[str, Any] | None = None) -> dict:

        parsed = self.parse_search(message)

        cfg = (mock_rules or {}).get("search_defaults", {})

        budget = parsed.max_price if parsed.max_price is not None else cfg.get("budget")

        avoid = parsed.avoid_materials or (

            list(cfg.get("avoid_materials", []))

            if cfg.get("avoid_materials_trigger") and cfg["avoid_materials_trigger"] in message

            else []

        )

        tags = parsed.tags

        if not tags:

            durable_kw = cfg.get("durable_keywords", [])

            durable_tags = cfg.get("durable_tags", [])

            if any(k in message for k in durable_kw):

                tags = list(durable_tags)

        backpack_kw = cfg.get("backpack_keyword", "")

        query = backpack_kw if backpack_kw and backpack_kw in message else parsed.query

        return {

            "query": query,

            "max_price": budget,

            "avoid_materials": avoid,

            "tags": tags,

            "category": parsed.category or self.default_category,

        }





# 从当前激活行业包构造解析器

def active_intent_parser() -> IntentParser:

    from app.infra.industry import get_active_industry

    pkg = get_active_industry()

    return IntentParser(pkg.intent_rules, default_category=pkg.default_category)
