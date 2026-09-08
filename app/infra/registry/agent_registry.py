"""Agent 注册表 - AI Infra 统一管理收口."""



from dataclasses import dataclass, field  # 导入数据类工具

from typing import Any  # 导入任意类型注解





# 已注册 Agent 的描述元数据

@dataclass

class AgentDescriptor:

    name: str  # Agent 唯一名称

    description: str  # 人类可读说明

    context: str  # 所属限界上下文

    instance: Any = None  # 可选运行时实例引用

    tags: list[str] = field(default_factory=list)  # 检索标签





# Agent 注册表：跨上下文 Agent 的统一登记与查询

class AgentRegistry:

    # 初始化空注册表

    def __init__(self) -> None:

        self._agents: dict[str, AgentDescriptor] = {}  # name -> 描述符



    # 登记一个 Agent

    def register(

        self,

        name: str,  # Agent 名称

        description: str,  # 说明

        context: str,  # 限界上下文

        instance: Any = None,  # 可选实例

        tags: list[str] | None = None,  # 可选标签

    ) -> None:

        self._agents[name] = AgentDescriptor(

            name=name,

            description=description,

            context=context,

            instance=instance,

            tags=tags or [],

        )



    # 按名称获取描述符

    def get(self, name: str) -> AgentDescriptor | None:

        return self._agents.get(name)



    # 列出全部 Agent 描述符

    def list_agents(self, *, context: str | None = None) -> list[AgentDescriptor]:

        items = list(self._agents.values())  # 全部条目

        if context:  # 按上下文过滤

            items = [a for a in items if a.context == context]

        return items  # 返回列表



    # 返回注册表快照，供控制台或 API 展示

    def snapshot(self) -> list[dict[str, Any]]:

        return [

            {

                "name": a.name,

                "description": a.description,

                "context": a.context,

                "tags": a.tags,

                "has_instance": a.instance is not None,

            }

            for a in self._agents.values()

        ]
