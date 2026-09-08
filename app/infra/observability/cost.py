"""Token 用量与成本核算."""





from dataclasses import dataclass, field  # 导入数据类工具

from typing import Any  # 导入类型注解



from app.config import settings  # 导入全局配置





# 单次 LLM 调用的 Token 与成本快照

@dataclass

class TokenUsage:

    model: str  # 模型名称

    prompt_tokens: int  # 输入 Token 数

    completion_tokens: int  # 输出 Token 数

    total_tokens: int  # 合计 Token 数

    cost_usd: float  # 折算美元成本





# 按字符粗估 Token 数（mock 模式与 live 响应缺失 usage 时的兜底）

def estimate_tokens(text: str) -> int:

    if not text:  # 空文本

        return 0

    return max(1, len(text) // 4)  # 约 4 字符 1 Token





# 根据模型单价计算美元成本

def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> float:

    _ = model  # 预留按模型差异化定价扩展点

    prompt_cost = (prompt_tokens / 1000.0) * settings.llm_prompt_cost_per_1k  # 输入成本

    completion_cost = (completion_tokens / 1000.0) * settings.llm_completion_cost_per_1k  # 输出成本

    return round(prompt_cost + completion_cost, 8)  # 保留足够精度





# 跨租户累计 Token 与成本

class CostTracker:

    """累计 Token 消耗与美元成本，支持按租户分摊."""



    def __init__(self) -> None:

        self.total_prompt_tokens: int = 0  # 全局输入 Token

        self.total_completion_tokens: int = 0  # 全局输出 Token

        self.total_cost_usd: float = 0.0  # 全局美元成本

        self.by_tenant: dict[str, dict[str, float | int]] = {}  # 租户维度累计



    # 记录一次 LLM 调用的 Token 与成本

    def record(self, usage: TokenUsage, *, tenant_id: str = "default") -> None:

        self.total_prompt_tokens += usage.prompt_tokens  # 累加全局输入

        self.total_completion_tokens += usage.completion_tokens  # 累加全局输出

        self.total_cost_usd = round(self.total_cost_usd + usage.cost_usd, 8)  # 累加全局成本



        bucket = self.by_tenant.setdefault(  # 初始化或读取租户桶

            tenant_id,

            {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "cost_usd": 0.0},

        )

        bucket["prompt_tokens"] = int(bucket["prompt_tokens"]) + usage.prompt_tokens  # 租户输入

        bucket["completion_tokens"] = int(bucket["completion_tokens"]) + usage.completion_tokens  # 租户输出

        bucket["total_tokens"] = int(bucket["total_tokens"]) + usage.total_tokens  # 租户合计

        bucket["cost_usd"] = round(float(bucket["cost_usd"]) + usage.cost_usd, 8)  # 租户成本



    # 从消息与回复文本估算 Token 用量（mock 专用）

    def estimate_from_messages(

        self,

        messages: list[dict[str, Any]],

        *,

        model: str,

        completion_text: str = "",

    ) -> TokenUsage:

        prompt_text = "\n".join(str(m.get("content") or "") for m in messages)  # 拼接输入文本

        prompt_tokens = estimate_tokens(prompt_text)  # 估算输入 Token

        completion_tokens = estimate_tokens(completion_text)  # 估算输出 Token

        total_tokens = prompt_tokens + completion_tokens  # 合计

        cost_usd = calculate_cost(model, prompt_tokens, completion_tokens)  # 折算成本

        return TokenUsage(model, prompt_tokens, completion_tokens, total_tokens, cost_usd)  # 返回快照



    # 导出成本快照

    def snapshot(self) -> dict[str, Any]:

        return {

            "total_prompt_tokens": self.total_prompt_tokens,  # 全局输入

            "total_completion_tokens": self.total_completion_tokens,  # 全局输出

            "total_tokens": self.total_prompt_tokens + self.total_completion_tokens,  # 全局合计

            "total_cost_usd": self.total_cost_usd,  # 全局成本

            "by_tenant": self.by_tenant,  # 租户分摊

        }

