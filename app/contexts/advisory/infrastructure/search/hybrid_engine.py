"""混合检索引擎 - 语义 + 全文 + 标签加权."""



import json  # 导入 JSON 解析模块

from pathlib import Path  # 导入路径处理模块



from app.config import settings  # 导入全局配置

from app.contexts.advisory.domain.product import Product  # 导入商品领域实体

from app.infra.embedding.encoder import TripleTowerEncoder, cosine  # 导入三塔编码器与余弦相似度





# OpenSearch 风格的混合召回：Semantic + FullText + Tags

class HybridSearchEngine:

    """OpenSearch 风格的混合召回：Semantic + FullText + Tags."""



    # 从商品目录 JSON 加载商品并初始化编码器

    def __init__(self, catalog_path: Path, encoder: TripleTowerEncoder | None = None) -> None:

        self.encoder = encoder or TripleTowerEncoder()  # 使用传入编码器或默认实例

        raw = json.loads(catalog_path.read_text(encoding="utf-8"))  # 读取并解析商品 JSON

        self.products = [Product.from_dict(item) for item in raw]  # 转为 Product 实体列表



    # 混合检索：语义+全文+标签加权排序

    def search(

        self,

        *,

        query: str,  # 检索关键词

        user_profile: str = "",  # 用户画像，用于个性化语义分

        max_price: float | None = None,  # 最高价格

        avoid_materials: list[str] | None = None,  # 需避开的材质

        required_tags: list[str] | None = None,  # 必需标签

        category: str | None = None,  # 分类过滤

        platform: str | None = None,  # 平台过滤

        limit: int = 5,  # 返回数量

    ) -> list[dict]:

        avoid_materials = avoid_materials or []  # 默认空材质黑名单

        required_tags = required_tags or []  # 默认空标签要求

        q_vec = self.encoder.encode_query(query)  # 编码查询向量

        u_vec = self.encoder.encode_user(user_profile) if user_profile else None  # 有画像时编码用户向量



        scored: list[tuple[float, Product]] = []  # 评分与商品元组列表

        for p in self.products:  # 遍历全部商品

            if max_price is not None and p.price.amount > max_price:  # 超预算过滤

                continue

            if category and p.category != category:  # 分类不匹配

                continue

            if platform and p.platform != platform:  # 平台不匹配

                continue

            if any(m in p.materials for m in avoid_materials):  # 含需避开材质

                continue



            i_vec = self.encoder.encode_item(p.title, p.description, p.tags)  # 编码商品向量

            semantic = cosine(q_vec, i_vec)  # 查询-商品语义相似度

            if u_vec:  # 有个性化向量时融合

                semantic = 0.7 * semantic + 0.3 * cosine(u_vec, i_vec)  # 70% 查询 + 30% 用户



            fulltext = self._fulltext_score(query, p)  # 全文匹配分

            tag_score = self._tag_score(required_tags, p)  # 标签匹配分

            final = (

                settings.search_weight_semantic * semantic

                + settings.search_weight_fulltext * fulltext

                + settings.search_weight_tags * tag_score

                + p.rating * 0.05  # 评分小幅加权

            )

            if final > 0 or (not query and not required_tags):  # 有分或无查询条件时保留

                scored.append((final, p))



        scored.sort(key=lambda x: (-x[0], -x[1].rating, x[1].price.amount))  # 按分数、评分、价格排序

        return [p.to_card() for _, p in scored[:limit]]  # 取 Top-N 转卡片



    # 计算查询与商品的全文匹配分数

    @staticmethod

    def _fulltext_score(query: str, product: Product) -> float:

        if not query:  # 空查询

            return 0.0

        text = f"{product.title} {product.description}".lower()  # 合并标题与描述

        hits = sum(1 for ch in query if ch in text)  # 统计查询字符在文本中的命中数

        return min(1.0, hits / max(len(query), 1))  # 归一化到 [0,1]



    # 计算必需标签与商品的匹配比例

    @staticmethod

    def _tag_score(tags: list[str], product: Product) -> float:

        if not tags:  # 无标签要求

            return 0.0

        matched = sum(1 for t in tags if t in product.tags or t in product.title)  # 标签或标题命中数

        return matched / len(tags)  # 匹配比例



    # Embedding 失败时的关键词降级检索

    def keyword_fallback(self, query: str, limit: int = 5) -> list[dict]:

        """Embedding 失败时的关键词降级检索."""

        q = query.lower()  # 查询转小写

        hits = [p for p in self.products if q in p.title.lower() or q in p.description.lower()]  # 子串匹配

        hits.sort(key=lambda p: -p.rating)  # 按评分降序

        return [p.to_card() for p in hits[:limit]]  # 返回 Top-N 卡片


