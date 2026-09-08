"""RAG 引擎门面 - 编排切分、嵌入、向量库、混合检索与重排."""



from pathlib import Path  # 导入路径处理

from typing import Any  # 导入类型注解



from app.config import settings  # 导入全局配置

from app.infra.embedding.encoder import TripleTowerEncoder  # 导入三塔编码器

from app.infra.rag.chunker import TextChunker  # 导入文本切分器

from app.infra.rag.document import ScoredChunk  # 导入评分块类型

from app.infra.rag.reranker import Reranker  # 导入重排序器

from app.infra.rag.retriever import HybridRetriever  # 导入混合检索器

from app.infra.rag.vector_store import InMemoryVectorStore  # 导入内存向量库





# 通用 RAG 引擎：不含业务语义，仅处理文档块检索

class RagEngine:

    """通用 RAG 引擎：不含业务语义，仅处理文档块检索."""



    # 组装切分器、向量库、检索器与重排器

    def __init__(

        self,

        *,

        encoder: TripleTowerEncoder | None = None,

        knowledge_dir: Path | None = None,

        chunker: TextChunker | None = None,

        store: InMemoryVectorStore | None = None,

    ) -> None:

        self.encoder = encoder or TripleTowerEncoder()  # 编码器，默认三塔实例

        self.knowledge_dir = knowledge_dir or settings.knowledge_dir  # 知识目录

        self.chunker = chunker or TextChunker()  # 切分器

        self.store = store or InMemoryVectorStore()  # 向量库

        self.retriever = HybridRetriever(self.store)  # 混合检索器

        self.reranker = Reranker()  # 重排序器

        self._loaded = False  # 是否已完成索引加载



    # 从知识目录加载 Markdown 并建立向量索引

    async def load_sources(self, patterns: tuple[str, ...] = ("*.md",)) -> int:

        if not settings.rag_enabled:  # RAG 关闭时跳过

            return 0



        if not self.knowledge_dir.exists():  # 目录不存在

            return 0



        total = 0  # 累计块数

        for pattern in patterns:  # 遍历 glob 模式

            for path in sorted(self.knowledge_dir.glob(pattern)):  # 排序保证确定性

                if not path.is_file():  # 跳过非文件

                    continue

                chunks = self.chunker.chunk_file(path)  # 切分文件

                if not chunks:  # 无块跳过

                    continue

                embeddings: list[list[float]] = []  # 向量列表

                for chunk in chunks:  # 逐块嵌入

                    vector = await self.encoder.embed_live(chunk.text)  # 异步 live/mock 嵌入

                    embeddings.append(vector)  # 追加向量

                self.store.upsert(chunks, embeddings)  # 写入向量库

                total += len(chunks)  # 累计块数



        self._loaded = total > 0  # 有块则标记已加载

        return total  # 返回块总数



    # 检索知识块并返回可序列化结果

    async def query(self, query: str, *, top_k: int | None = None) -> list[dict[str, Any]]:

        if not settings.rag_enabled or not self._loaded:  # 未启用或未加载

            return []



        if not query.strip():  # 空查询

            return []



        limit = top_k or settings.rag_top_k  # 召回数量

        query_vector = await self.encoder.embed_live(f"query:{query}")  # 编码查询向量

        candidates = self.retriever.retrieve(query, query_vector, top_k=max(limit * 2, limit))  # 混合召回

        reranked = await self.reranker.rerank(query, candidates)  # 重排

        return [self._to_payload(item) for item in reranked[:limit]]  # 截断并序列化



    # 将评分块转为下游可用的 dict

    @staticmethod

    def _to_payload(item: ScoredChunk) -> dict[str, Any]:

        return {  # 返回结构化命中

            "id": item.chunk.id,

            "text": item.chunk.text,

            "source": item.chunk.source,

            "score": round(item.score, 4),

            "semantic_score": round(item.semantic_score, 4),

            "keyword_score": round(item.keyword_score, 4),

            "metadata": item.chunk.metadata,

        }



    # 返回当前索引块数量

    def indexed_chunks(self) -> int:

        return self.store.size()  # 向量库大小
