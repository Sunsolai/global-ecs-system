"""Agent 基类与工具契约标准化."""



from abc import ABC, abstractmethod  # 导入抽象基类装饰器

from dataclasses import dataclass, field  # 导入数据类工具

from typing import Any, Awaitable, Callable  # 导入类型注解



from app.infra.agentcore.loop import AgentLoop, AgentResult  # 导入 ReAct 循环与结果类型

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.llm.client import LLMClient  # 导入 LLM 客户端

from app.infra.observability.logger import TraceLogger  # 导入追踪日志器





ToolHandler = Callable[..., Awaitable[Any]]  # 工具异步处理函数类型别名





# 标准化工具契约：schema + handler 一体描述

@dataclass

class ToolSpec:

    name: str  # 工具名称

    description: str  # 工具说明

    parameters: dict[str, Any]  # JSON Schema 参数定义

    handler: ToolHandler  # 异步处理函数

    tags: list[str] = field(default_factory=list)  # 可选标签，便于注册表检索



    # 转为 OpenAI Function Calling schema 字典

    def to_openai_schema(self) -> dict[str, Any]:

        return {

            "name": self.name,  # 工具名

            "description": self.description,  # 描述

            "parameters": self.parameters,  # 参数 schema

        }





# 将 legacy dict[str, tuple[dict, handler]] 转为 ToolSpec 列表

def tools_from_legacy(tools: dict[str, tuple[dict, ToolHandler]]) -> list[ToolSpec]:

    specs: list[ToolSpec] = []  # 结果列表

    for _key, (schema, handler) in tools.items():  # 遍历 legacy 注册表

        specs.append(

            ToolSpec(

                name=schema.get("name", _key),  # 优先 schema 内名称

                description=schema.get("description", ""),  # 描述

                parameters=schema.get("parameters", {"type": "object", "properties": {}}),  # 参数

                handler=handler,  # 处理函数

            )

        )

    return specs  # 返回标准化列表





# 将 ToolSpec 列表转回 AgentLoop 所需的 dict 格式

def tools_to_legacy(specs: list[ToolSpec]) -> dict[str, tuple[dict, ToolHandler]]:

    legacy: dict[str, tuple[dict, ToolHandler]] = {}  # 结果 dict

    for spec in specs:  # 遍历规格

        legacy[spec.name] = (spec.to_openai_schema(), spec.handler)  # 写入 legacy 形态

    return legacy  # 返回兼容 dict





# Agent 基类：统一 name / tools / loop 构造与一次 run 入口

class AgentBase(ABC):

    name: str = "agent"  # Agent 标识名

    description: str = ""  # Agent 人类可读描述

    context: str = ""  # 所属限界上下文标识



    # 子类实现：返回本 Agent 持有的 ToolSpec 列表

    @abstractmethod

    def build_tools(self) -> list[ToolSpec]: ...





    # 组装 AgentLoop，子类可覆写 max_iterations 等

    def create_loop(

        self,

        llm: LLMClient,  # LLM 客户端

        trace: TraceLogger,  # 追踪器

        system_prompt: str,  # 系统 Prompt

        *,

        max_iterations: int | None = None,  # 可选迭代上限

    ) -> AgentLoop:

        tools = tools_to_legacy(self.build_tools())  # 标准化工具转 legacy

        return AgentLoop(

            llm,

            tools,

            trace,

            system_prompt=system_prompt,

            max_iterations=max_iterations,

            agent_name=self.name,

        )





    # 默认 run：委托 loop.run，子类可覆写编排逻辑

    async def run(

        self,

        ctx: RequestContext,  # 请求上下文

        message: str,  # 用户消息

        loop: AgentLoop,  # 已组装的循环实例

        *,

        context: list[dict[str, str]] | None = None,  # 可选历史

        extra_system: str = "",  # 追加 system 片段

    ) -> AgentResult:

        return await loop.run(

            session_id=ctx.session_id,

            user_message=message,

            context=context,

            extra_system=extra_system,

        )
