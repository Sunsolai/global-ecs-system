"""商品检索用例 - 双路召回 + RAG 知识增强 + 卡片内联."""



import hashlib  # 导入哈希模块，用于压缩缓存键



from app.contexts.advisory.domain.ports import PreferenceRepository, ProductSearchEngine  # 导入领域出站端口

from app.infra.context import RequestContext, current_context  # 导入请求上下文与读取函数

from app.infra.ports import CachePort  # 导入缓存端口

from app.infra.rag.engine import RagEngine  # 导入通用 RAG 引擎





# 商品目录检索用例，封装缓存、混合召回与 RAG 知识增强

class CatalogSearchUseCase:

    # 注入检索引擎、缓存、可选 RAG 引擎与用户偏好仓储

    def __init__(

        self,

        engine: ProductSearchEngine,

        cache: CachePort,

        *,

        rag: RagEngine | None = None,

        prefs: PreferenceRepository | None = None,

    ) -> None:

        self.engine = engine  # 保存检索引擎端口

        self.cache = cache  # 保存缓存端口

        self.rag = rag  # 可选 RAG 引擎

        self.prefs = prefs  # 可选偏好仓储，用于自动解析用户画像

        self.default_category = "general"  # 行业包默认分类，composition 注入



    # 执行商品检索，支持多种过滤条件

    async def execute(

        self,

        *,

        query: str,  # 检索关键词

        user_profile: str = "",  # 用户画像文本，用于个性化召回

        max_price: float | None = None,  # 最高价格过滤

        avoid_materials: list[str] | None = None,  # 需避开的材质列表

        tags: list[str] | None = None,  # 必需标签列表

        category: str | None = None,  # 商品分类，None 时使用行业包默认值

        platform: str | None = None,  # 平台过滤

        limit: int = 5,  # 返回数量上限

        ctx: RequestContext | None = None,  # 请求上下文，缺省时从上下文变量读取

    ) -> dict:

        ctx = ctx or current_context()  # 解析生效的请求上下文

        user_profile = await self._resolve_profile(ctx, user_profile)  # 自动补全用户画像

        category = category or self.default_category  # 缺省时使用行业包默认分类



        cache_key = self._cache_key(ctx, query, user_profile, max_price, avoid_materials, tags, category, platform, limit)  # 构造隔离的缓存键

        cached = await self.cache.get(cache_key)  # 尝试读取缓存

        if cached:  # 命中缓存直接返回

            if isinstance(cached, dict):  # 新格式：完整 payload

                cached.setdefault("cached", True)  # 标记缓存命中

                cached.setdefault("recall_path", "cache")  # 标记召回路径

                return cached

            return {"products": cached, "count": len(cached), "cached": True, "recall_path": "cache"}  # 兼容旧格式



        knowledge_hits: list[dict] = []  # RAG 知识命中

        if self.rag:  # 注入 RAG 时并行检索知识块

            knowledge_hits = await self.rag.query(query)



        try:

            products = self.engine.search(  # 调用混合检索引擎

                query=query,

                user_profile=user_profile,

                max_price=max_price,

                avoid_materials=avoid_materials,

                required_tags=tags,

                category=category,

                platform=platform,

                limit=limit,

            )

            recall_path = "hybrid:semantic+fulltext+tags"  # 记录召回路径为混合检索

            if knowledge_hits:  # 有知识命中时追加 RAG 路径标记

                recall_path = f"{recall_path}+rag"

        except Exception:

            products = self.engine.keyword_fallback(query, limit=limit)  # 异常时降级为关键词检索

            recall_path = "fallback:keyword"  # 记录召回路径为关键词降级



        payload = {  # 组装完整返回体

            "products": products,

            "count": len(products),

            "cached": False,

            "recall_path": recall_path,

            "knowledge_hits": knowledge_hits,

            "knowledge_context": self._format_knowledge(knowledge_hits),

        }

        await self.cache.set(cache_key, payload)  # 写入缓存供后续复用

        return payload  # 返回检索结果



    # 解析用户画像：显式传入优先，否则从偏好仓储加载

    async def _resolve_profile(self, ctx: RequestContext, user_profile: str) -> str:

        if user_profile.strip():  # 调用方已传入画像

            return user_profile

        if not self.prefs:  # 未注入偏好仓储

            return ""

        pref = await self.prefs.load_preference(ctx.tenant_id, ctx.user_id)  # 加载长期偏好

        return pref.to_profile_text()  # 转为画像文本



    # 将 RAG 命中格式化为可读上下文，供 Agent 注入

    @staticmethod

    def _format_knowledge(hits: list[dict]) -> str:

        if not hits:  # 无命中

            return ""

        lines = ["相关知识："]  # 上下文首行

        for hit in hits:  # 遍历命中块

            source = hit.get("source", "")  # 来源路径

            text = hit.get("text", "")  # 块正文

            lines.append(f"- [{source}] {text}")  # 追加一行

        return "\n".join(lines)  # 合并为多行文本



    # 构造缓存键：纳入租户与用户画像，避免跨租户与跨用户串号

    @staticmethod

    def _cache_key(

        ctx: RequestContext,

        query: str,

        user_profile: str,

        max_price: float | None,

        avoid_materials: list[str] | None,

        tags: list[str] | None,

        category: str | None,

        platform: str | None,

        limit: int,

    ) -> str:

        profile_digest = hashlib.md5(user_profile.encode("utf-8")).hexdigest()[:8] if user_profile else "-"  # 画像摘要，避免键过长

        parts = [  # 参与缓存键的全部区分维度

            ctx.tenant_id,

            profile_digest,

            ctx.currency,

            query,

            str(max_price),

            ",".join(sorted(avoid_materials or [])),

            ",".join(sorted(tags or [])),

            str(category),

            str(platform),

            str(limit),

        ]

        return "search:" + "|".join(parts)  # 拼接为最终缓存键
