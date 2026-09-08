"""通用 RAG 引擎包 - 切分 / 嵌入 / 向量库 / 混合检索 / 重排."""



from app.infra.rag.engine import RagEngine  # 导出 RAG 引擎门面

from app.infra.rag.document import DocumentChunk, ScoredChunk  # 导出文档块与评分块类型



__all__ = ["RagEngine", "DocumentChunk", "ScoredChunk"]  # 公开 API
