"""Embedding 服务 - Query/User/Item 三塔编码."""



import hashlib  # 导入哈希算法模块

import math  # 导入数学函数

import re  # 导入正则表达式模块

from typing import Iterable  # 导入可迭代类型注解





# 将文本分词为中英文及数字 token

def _tokenize(text: str) -> list[str]:

    return re.findall(r"[\u4e00-\u9fff]+|[a-zA-Z0-9]+", text.lower())  # 匹配中文词块或英数字





# Mock embedding：确定性哈希向量，无 API Key 时可用

def _hash_embed(text: str, dim: int = 64) -> list[float]:

    """Mock embedding：确定性哈希向量，无 API Key 时可用."""

    vec = [0.0] * dim  # 初始化零向量

    for tok in _tokenize(text):  # 遍历每个 token

        h = int(hashlib.md5(tok.encode()).hexdigest(), 16)  # MD5 哈希转整数

        vec[h % dim] += 1.0  # 按哈希取模累加对应维度

    norm = math.sqrt(sum(v * v for v in vec)) or 1.0  # 计算 L2 范数，零向量时用 1

    return [v / norm for v in vec]  # 归一化后返回





# 计算两个向量的余弦相似度（已归一化向量点积）

def cosine(a: list[float], b: list[float]) -> float:

    return sum(x * y for x, y in zip(a, b))  # 对应元素相乘求和





# Query / User / Item 三塔独立编码，语义通道与个性化通道解耦

class TripleTowerEncoder:

    """Query / User / Item 三塔独立编码，语义通道与个性化通道解耦."""



    # 编码查询文本向量

    def encode_query(self, query: str) -> list[float]:

        return self._encode_sync(f"query:{query}")  # 加 query 前缀后编码



    # 编码用户画像向量

    def encode_user(self, profile: str) -> list[float]:

        return self._encode_sync(f"user:{profile}")  # 加 user 前缀后编码



    # 编码商品 Item 向量（标题+描述+标签）

    def encode_item(self, title: str, description: str, tags: Iterable[str]) -> list[float]:

        text = f"item:{title} {description} {' '.join(tags)}"  # 拼接 item 文本

        return self._encode_sync(text)  # 编码 item 文本



    # 同步编码入口：mock 走哈希，live 走 OpenAI 同步 API

    def _encode_sync(self, text: str) -> list[float]:

        from app.config import settings  # 延迟导入配置



        if settings.resolved_embedding_mode() == "mock":  # mock 模式

            return _hash_embed(text)  # 确定性哈希向量

        return self._embed_sync(text)  # live 模式调用真实 API



    # 同步调用 Embedding API（供混合检索等同步路径使用）

    def _embed_sync(self, text: str) -> list[float]:

        from app.config import settings  # 延迟导入配置

        from openai import OpenAI  # 导入 OpenAI 同步客户端



        client = OpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)  # 创建客户端

        resp = client.embeddings.create(model=settings.embedding_model, input=text)  # 调用嵌入 API

        return resp.data[0].embedding  # 返回嵌入向量



    # 异步调用真实 Embedding API（live 模式，RAG 索引与检索主路径）

    async def embed_live(self, text: str) -> list[float]:

        from app.config import settings  # 延迟导入配置

        from openai import AsyncOpenAI  # 导入 OpenAI 异步客户端



        if settings.resolved_embedding_mode() == "mock":  # mock 模式降级哈希

            return _hash_embed(text)



        client = AsyncOpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url)  # 创建客户端

        resp = await client.embeddings.create(model=settings.embedding_model, input=text)  # 调用嵌入 API

        return resp.data[0].embedding  # 返回嵌入向量
