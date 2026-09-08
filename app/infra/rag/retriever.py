"""混合检索器 - 语义向量 + 关键词匹配融合."""



import re  # 导入正则表达式



from app.config import settings  # 导入全局配置

from app.infra.rag.document import ScoredChunk  # 导入评分块类型

from app.infra.rag.vector_store import InMemoryVectorStore  # 导入内存向量库





# 混合检索：向量 Top-K 与关键词 Top-K 加权融合

class HybridRetriever:

    """混合检索：向量 Top-K 与关键词 Top-K 加权融合."""



    # 注入向量库实例

    def __init__(self, store: InMemoryVectorStore) -> None:

        self.store = store  # 保存向量库引用



    # 执行混合检索并返回融合后的候选块

    def retrieve(self, query: str, query_vector: list[float], *, top_k: int) -> list[ScoredChunk]:

        semantic_hits = self.store.search(query_vector, top_k=max(top_k * 2, top_k))  # 语义召回

        keyword_hits = self._keyword_search(query, top_k=max(top_k * 2, top_k))  # 关键词召回

        merged: dict[str, ScoredChunk] = {}  # 按块 ID 去重合并



        alpha = settings.rag_hybrid_alpha  # 语义通道权重



        for hit in semantic_hits:  # 合并语义分

            merged[hit.chunk.id] = ScoredChunk(

                chunk=hit.chunk,

                score=alpha * hit.semantic_score,

                semantic_score=hit.semantic_score,

                keyword_score=0.0,

            )



        for hit in keyword_hits:  # 叠加关键词分

            existing = merged.get(hit.chunk.id)  # 查找是否已有

            if existing:  # 已存在则融合

                existing.keyword_score = hit.keyword_score  # 写入关键词分

                existing.score = alpha * existing.semantic_score + (1.0 - alpha) * hit.keyword_score  # 重算总分

                continue

            merged[hit.chunk.id] = ScoredChunk(  # 仅关键词命中

                chunk=hit.chunk,

                score=(1.0 - alpha) * hit.keyword_score,

                semantic_score=0.0,

                keyword_score=hit.keyword_score,

            )



        ranked = sorted(merged.values(), key=lambda item: -item.score)  # 按融合分排序

        return ranked[:top_k]  # 返回 Top-K



    # 简单关键词匹配：token 命中率

    def _keyword_search(self, query: str, *, top_k: int) -> list[ScoredChunk]:

        tokens = self._tokenize(query)  # 查询 token 列表

        if not tokens:  # 无 token 时返回空

            return []



        scored: list[ScoredChunk] = []  # 评分列表

        for chunk in self.store.all_chunks():  # 遍历全部块

            text = chunk.text.lower()  # 块文本小写

            hits = sum(1 for tok in tokens if tok in text)  # 命中 token 数

            if hits == 0:  # 无命中跳过

                continue

            score = hits / len(tokens)  # 归一化命中率

            scored.append(ScoredChunk(chunk=chunk, score=score, keyword_score=score))  # 追加结果



        scored.sort(key=lambda item: -item.score)  # 降序排序

        return scored[:top_k]  # 返回 Top-K



    # 将查询拆为中英文与数字 token

    @staticmethod

    def _tokenize(text: str) -> list[str]:

        return re.findall(r"[\u4e00-\u9fff]+|[a-zA-Z0-9]+", text.lower())  # 中英文数字 token
