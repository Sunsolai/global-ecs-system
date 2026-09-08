"""SearchAgent - CatalogSearchAgent."""



from pathlib import Path  # 导入路径处理模块



import yaml  # 导入 YAML 解析库



from app.infra.agentcore.loop import AgentLoop, AgentResult  # 导入 Agent 循环与结果类型

from app.infra.context import RequestContext  # 导入请求上下文

from app.contexts.advisory.application.usecases.catalog_search import CatalogSearchUseCase  # 导入商品检索用例

from app.config import settings  # 导入全局配置

from app.infra.llm.client import LLMClient  # 导入 LLM 客户端

from app.infra.observability.logger import TraceLogger  # 导入追踪日志器





# 商品目录搜索子 Agent

class SearchAgent:

    # 组装检索工具与 AgentLoop

    def __init__(

        self,

        llm: LLMClient,  # LLM 客户端

        catalog_uc: CatalogSearchUseCase,  # 商品检索用例

        trace: TraceLogger,  # 追踪日志器

        prompts_path: Path,  # Prompt YAML 文件路径

    ) -> None:

        prompts = yaml.safe_load(prompts_path.read_text(encoding="utf-8"))  # 加载 Prompt 配置

        tools = {

            "product_search": (  # 主检索工具

                {

                    "name": "product_search",

                    "description": "混合检索商品：语义+全文+标签，支持预算/材质/平台过滤",

                    "parameters": {

                        "type": "object",

                        "properties": {

                            "query": {"type": "string"},

                            "max_price": {"type": "number"},

                            "avoid_materials": {"type": "array", "items": {"type": "string"}},

                            "tags": {"type": "array", "items": {"type": "string"}},

                            "platform": {"type": "string"},

                            "limit": {"type": "integer", "default": 5},

                        },

                        "required": ["query"],

                    },

                },

                self._make_search(catalog_uc),  # 绑定检索处理函数

            ),

            "search_products": (  # 兼容别名工具

                {

                    "name": "search_products",

                    "description": "同 product_search，兼容别名",

                    "parameters": {

                        "type": "object",

                        "properties": {"query": {"type": "string"}, "max_price": {"type": "number"}},

                        "required": ["query"],

                    },

                },

                self._make_search(catalog_uc),  # 同一处理函数

            ),

        }

        self.loop = AgentLoop(

            llm, tools, trace,

            system_prompt=prompts["search_agent"],  # 搜索 Agent 系统 Prompt

            max_iterations=settings.sub_agent_max_iterations,  # 子 Agent 迭代上限

            agent_name="search",  # Agent 名称

        )



    # 工厂方法：创建调用 CatalogSearchUseCase 的异步 handler

    @staticmethod

    def _make_search(uc: CatalogSearchUseCase):

        async def handler(**kwargs):  # 异步工具处理函数

            return await uc.execute(**kwargs)  # 委托用例执行

        return handler



    # 运行搜索 Agent 一次对话

    async def run(self, ctx: RequestContext, message: str, user_profile: str = "") -> AgentResult:

        return await self.loop.run(

            session_id=ctx.session_id,

            user_message=message,

            extra_system=f"\n用户画像：{user_profile}" if user_profile else "",  # 有画像时注入 system

        )


