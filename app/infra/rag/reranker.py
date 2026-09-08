"""重排序器 - live HTTP 与 mock 本地规则双实现."""



import json  # 导入 JSON 模块

from typing import Any  # 导入类型注解



import httpx  # 导入 HTTP 客户端



from app.config import settings  # 导入全局配置

from app.infra.rag.document import ScoredChunk  # 导入评分块类型





# 重排序门面：有 reranker_url 时走 live，否则 mock 微调排序

class Reranker:

    """重排序门面：有 reranker_url 时走 live，否则 mock 微调排序."""



    # 解析运行模式

    def __init__(self) -> None:

        self.mode = settings.resolved_reranker_mode()  # live 或 mock



    # 对候选块重排并返回新顺序

    async def rerank(self, query: str, candidates: list[ScoredChunk]) -> list[ScoredChunk]:

        if not candidates:  # 无候选直接返回

            return []



        if self.mode == "live" and settings.reranker_url:  # live 模式且配置了 URL

            try:

                return await self._rerank_live(query, candidates)  # 调用外部重排服务

            except Exception:

                return self._rerank_mock(query, candidates)  # 失败降级 mock



        return self._rerank_mock(query, candidates)  # mock 模式



    # mock 重排：标题/正文关键词微调 + 原分融合

    @staticmethod

    def _rerank_mock(query: str, candidates: list[ScoredChunk]) -> list[ScoredChunk]:

        query_lower = query.lower()  # 查询小写

        reranked: list[ScoredChunk] = []  # 输出列表

        for item in candidates:  # 遍历候选

            bonus = 0.05 if query_lower and query_lower[:4] in item.chunk.text.lower() else 0.0  # 前缀命中加分

            reranked.append(  # 构造新评分块

                ScoredChunk(

                    chunk=item.chunk,

                    score=item.score + bonus,

                    semantic_score=item.semantic_score,

                    keyword_score=item.keyword_score,

                )

            )

        reranked.sort(key=lambda x: -x.score)  # 按新分排序

        return reranked  # 返回结果



    # live 重排：POST 到 reranker_url，期望返回 index 列表

    async def _rerank_live(self, query: str, candidates: list[ScoredChunk]) -> list[ScoredChunk]:

        payload = {  # 请求体

            "query": query,

            "documents": [item.chunk.text for item in candidates],

        }

        async with httpx.AsyncClient(timeout=settings.tool_timeout) as client:  # 异步 HTTP 客户端

            resp = await client.post(settings.reranker_url, json=payload)  # POST 重排

            resp.raise_for_status()  # 非 2xx 抛错

            data: dict[str, Any] = resp.json()  # 解析 JSON



        indices = data.get("indices")  # 期望字段 indices

        if isinstance(indices, list) and indices:  # 有效 index 列表

            ordered: list[ScoredChunk] = []  # 重排结果

            for idx in indices:  # 按返回顺序

                if isinstance(idx, int) and 0 <= idx < len(candidates):  # 合法下标

                    ordered.append(candidates[idx])  # 追加对应块

            if ordered:  # 有结果则返回

                return ordered



        scores = data.get("scores")  # 备选字段 scores

        if isinstance(scores, list) and len(scores) == len(candidates):  # 分数列表

            paired = sorted(  # 按分数排序

                zip(candidates, scores),

                key=lambda pair: float(pair[1]),

                reverse=True,

            )

            return [item for item, _ in paired]  # 返回重排块



        return self._rerank_mock(query, candidates)  # 响应格式不符则降级
