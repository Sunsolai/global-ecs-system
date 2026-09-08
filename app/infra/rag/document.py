"""RAG 文档块数据结构 - 不含业务语义."""



from dataclasses import dataclass, field  # 导入数据类与字段工厂

from typing import Any  # 导入任意类型注解





# 切分后的原始文档块

@dataclass

class DocumentChunk:

    id: str  # 块唯一标识

    text: str  # 块正文

    source: str  # 来源路径或 URI

    metadata: dict[str, Any] = field(default_factory=dict)  # 附加元数据（章节、序号等）





# 检索或重排后的带分文档块

@dataclass

class ScoredChunk:

    chunk: DocumentChunk  # 原始文档块

    score: float  # 综合相关度分数

    semantic_score: float = 0.0  # 语义向量分

    keyword_score: float = 0.0  # 关键词匹配分
