"""内存向量库 - 通用块存储与向量检索（mock/live 共用实现）."""



from app.infra.embedding.encoder import cosine  # 导入余弦相似度

from app.infra.rag.document import DocumentChunk, ScoredChunk  # 导入文档块类型





# 进程内向量库：适合开发与小规模知识库，无外部依赖

class InMemoryVectorStore:

    """进程内向量库：适合开发与小规模知识库，无外部依赖."""



    # 初始化空存储

    def __init__(self) -> None:

        self._records: list[tuple[DocumentChunk, list[float]]] = []  # (块, 向量) 列表



    # 批量写入或覆盖同 ID 块

    def upsert(self, chunks: list[DocumentChunk], embeddings: list[list[float]]) -> None:

        for chunk, embedding in zip(chunks, embeddings):  # 逐块写入

            self._records = [item for item in self._records if item[0].id != chunk.id]  # 去掉同 ID 旧记录

            self._records.append((chunk, embedding))  # 追加新记录



    # 按向量余弦相似度检索 Top-K

    def search(self, query_vector: list[float], *, top_k: int) -> list[ScoredChunk]:

        scored: list[ScoredChunk] = []  # 评分结果

        for chunk, vector in self._records:  # 遍历全部记录

            semantic = cosine(query_vector, vector)  # 计算语义分

            scored.append(ScoredChunk(chunk=chunk, score=semantic, semantic_score=semantic))  # 包装评分块

        scored.sort(key=lambda item: -item.score)  # 按分数降序

        return scored[:top_k]  # 返回 Top-K



    # 返回当前索引块数量

    def size(self) -> int:

        return len(self._records)  # 记录条数



    # 返回全部块（供关键词检索使用）

    def all_chunks(self) -> list[DocumentChunk]:

        return [chunk for chunk, _ in self._records]  # 提取块列表
