"""LLM-as-Judge - live / mock 双实现评测裁判."""





import json  # 导入 JSON 模块

import re  # 导入正则表达式

from dataclasses import dataclass  # 导入数据类

from typing import Any  # 导入类型注解





from app.config import settings  # 导入全局配置

from app.infra.llm.client import LLMClient  # 导入 LLM 客户端





# LLM 裁判单条评分结果

@dataclass

class JudgeScore:

    score: float  # 1-5 分

    passed: bool  # 是否达到最低分阈值

    reason: str = ""  # 评分理由

    mode: str = "mock"  # 实际使用的裁判模式





# LLM-as-Judge：对 Agent 回答做 relevance / accuracy 评分

class LLMJudge:

    # 注入 LLM 客户端

    def __init__(self, llm: LLMClient) -> None:

        self.llm = llm  # 保存 LLM 客户端

        self.mode = settings.resolved_eval_judge_mode()  # 解析裁判模式



    # 对单条 query + answer 打分

    async def score(

        self,

        *,

        query: str,

        answer: str,

        tool_trace: list[dict[str, Any]],

        rubric: str = "",

    ) -> JudgeScore:

        if not settings.eval_judge_enabled:  # 未启用裁判时直接通过

            return JudgeScore(score=5.0, passed=True, reason="裁判已关闭", mode="disabled")



        if self.mode == "mock":  # mock 模式走确定性启发式

            return self._mock_score(query=query, answer=answer, tool_trace=tool_trace)



        return await self._live_score(query=query, answer=answer, tool_trace=tool_trace, rubric=rubric)  # live 模式调 LLM



    # mock 裁判：基于回答长度与 query 关键词重叠的确定性打分

    def _mock_score(self, *, query: str, answer: str, tool_trace: list[dict[str, Any]]) -> JudgeScore:

        score = 4.0  # 基础分

        text = answer.strip()  # 去空白



        if len(text) >= 10:  # 回答非空且有实质内容

            score += 0.5



        tokens = [t for t in re.findall(r"[\u4e00-\u9fff]{2,}", query) if len(t) >= 2]  # 提取 query 中文词块

        if any(tok in text for tok in tokens):  # query 关键词命中回答

            score += 0.5



        if any(t.get("status") == "ok" for t in tool_trace):  # 有成功工具调用

            score = min(5.0, score + 0.2)



        score = min(5.0, score)  # 封顶 5 分

        passed = score >= settings.eval_judge_min_score  # 与阈值比较

        return JudgeScore(score=round(score, 2), passed=passed, reason="mock 启发式评分", mode="mock")



    # live 裁判：调用 LLM 输出 JSON 分数

    async def _live_score(

        self,

        *,

        query: str,

        answer: str,

        tool_trace: list[dict[str, Any]],

        rubric: str,

    ) -> JudgeScore:

        system = (

            "你是 Agent 评测裁判。根据用户问题、Agent 回答与工具调用轨迹，"

            "从相关性、准确性与有用性综合打分，范围 1-5。"

            "只输出 JSON：{\"score\": number, \"reason\": string}。"

        )

        if rubric:  # 用例自定义 rubric 追加到系统提示

            system += f"\n额外评分标准：{rubric}"



        user_payload = {

            "query": query,

            "answer": answer,

            "tool_trace": tool_trace,

        }

        messages = [

            {"role": "system", "content": system},

            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},

        ]



        try:

            resp = await self.llm.chat(messages, temperature=0.0)  # 低温保证稳定性

            raw = resp.get("content") or ""  # 提取回复文本

            data = self._parse_json(raw)  # 解析 JSON

            score = float(data.get("score", 3.0))  # 读取分数

            reason = str(data.get("reason", ""))  # 读取理由

            passed = score >= settings.eval_judge_min_score  # 阈值判定

            return JudgeScore(score=round(score, 2), passed=passed, reason=reason, mode="live")

        except Exception as exc:  # 解析或调用失败时保守不通过

            return JudgeScore(score=0.0, passed=False, reason=f"live 裁判失败: {exc}", mode="live")



    # 从 LLM 回复中提取 JSON 对象

    @staticmethod

    def _parse_json(text: str) -> dict[str, Any]:

        text = text.strip()  # 去空白

        try:

            return json.loads(text)  # 整段即 JSON

        except json.JSONDecodeError:

            pass



        match = re.search(r"\{.*\}", text, re.DOTALL)  # 尝试截取 JSON 块

        if match:

            return json.loads(match.group(0))



        raise ValueError("无法解析裁判 JSON 输出")

