"""TradeAgent - OrderTradeAgent."""



from contextvars import ContextVar  # 导入上下文变量，保证并发下购物上下文不串号

from pathlib import Path  # 导入路径处理模块



import yaml  # 导入 YAML 解析库



from app.config import settings  # 导入全局配置

from app.contexts.advisory.application.usecases.cart_usecases import CartUseCases  # 导入购物车用例

from app.contexts.advisory.application.usecases.checkout_usecase import CheckoutUseCase  # 导入结账用例

from app.contexts.advisory.domain.address import ShippingAddress  # 导入收货地址

from app.contexts.advisory.domain.session import ShoppingContext  # 导入购物上下文

from app.infra.agentcore.loop import AgentLoop, AgentResult  # 导入 Agent 循环与结果

from app.infra.context import RequestContext, current_context  # 导入请求上下文与读取函数

from app.infra.llm.client import LLMClient  # 导入 LLM 客户端

from app.infra.observability.logger import TraceLogger  # 导入追踪日志器



_shopping_ctx: ContextVar[ShoppingContext | None] = ContextVar("globex_shopping_context", default=None)  # 当前协程的购物上下文





# 订单交易子 Agent：购物车、跨境结账、查单、取消

class TradeAgent:

    # 注册交易相关工具并创建 AgentLoop

    def __init__(

        self,

        llm: LLMClient,  # LLM 客户端

        checkout: CheckoutUseCase,  # 跨境结账用例

        cart_uc: CartUseCases,  # 购物车用例

        trace: TraceLogger,  # 追踪日志器

        prompts_path: Path,  # Prompt 文件路径

    ) -> None:

        prompts = yaml.safe_load(prompts_path.read_text(encoding="utf-8"))  # 加载 Prompt 配置



        # 加入购物车

        async def add_to_cart(product_id: str, quantity: int = 1):

            cart = await cart_uc.add_item(current_context(), product_id, quantity)

            return {"cart": cart.to_dict()}



        # 查看购物车

        async def get_cart():

            cart = await cart_uc.get_cart(current_context())

            return {"cart": cart.to_dict()}



        # 购物车结账（含关税/运费/幂等）

        async def checkout_cart(idempotency_key: str = "", recipient: str = "", country: str = "", city: str = "", street: str = ""):

            ctx = current_context()

            shopping = _shopping_ctx.get()

            addr = None

            if recipient or country:

                addr = ShippingAddress(

                    recipient=recipient or "guest",

                    country=(country or (shopping.shipping_country if shopping else ctx.shipping_country)).upper(),

                    province="",

                    city=city or "",

                    street=street or "",

                    postal_code="",

                )

            order = await checkout.checkout_cart(ctx, idempotency_key=idempotency_key or None, address=addr)

            return {"order": order.to_dict()}



        # 单商品快速下单（兼容旧工具名）

        async def create_order(product_id: str, product_title: str = "", amount: float = 0, idempotency_key: str = ""):

            ctx = current_context()

            shopping = _shopping_ctx.get()

            addr = ShippingAddress(

                recipient=shopping.buyer_name if shopping else "guest",

                country=(shopping.shipping_country if shopping else ctx.shipping_country).upper(),

                province="",

                city="",

                street="",

                postal_code="",

            ) if shopping else None

            order = await checkout.checkout_single(

                ctx,

                product_id=product_id,

                product_title=product_title,

                amount=amount,

                idempotency_key=idempotency_key or None,

                address=addr,

            )

            return {"order": order.to_dict()}



        async def query_orders():

            items = await checkout.query_orders(current_context())

            return {"orders": [o.to_dict() for o in items]}



        async def cancel_order(order_id: str):

            order = await checkout.cancel_order(current_context(), order_id)

            return {"order": order.to_dict()}



        tools = {

            "add_to_cart": (

                {"name": "add_to_cart", "description": "添加商品到购物车", "parameters": {

                    "type": "object",

                    "properties": {

                        "product_id": {"type": "string"},

                        "quantity": {"type": "integer"},

                    },

                    "required": ["product_id"],

                }}, add_to_cart,

            ),

            "get_cart": (

                {"name": "get_cart", "description": "查看当前购物车", "parameters": {"type": "object", "properties": {}}},

                get_cart,

            ),

            "checkout_cart": (

                {"name": "checkout_cart", "description": "购物车跨境结账（含关税运费）", "parameters": {

                    "type": "object",

                    "properties": {

                        "idempotency_key": {"type": "string"},

                        "recipient": {"type": "string"},

                        "country": {"type": "string"},

                        "city": {"type": "string"},

                        "street": {"type": "string"},

                    },

                }}, checkout_cart,

            ),

            "create_order": (

                {"name": "create_order", "description": "单商品快速下单（含关税运费）", "parameters": {

                    "type": "object",

                    "properties": {

                        "product_id": {"type": "string"},

                        "product_title": {"type": "string"},

                        "amount": {"type": "number"},

                        "idempotency_key": {"type": "string"},

                    },

                    "required": ["product_id"],

                }}, create_order,

            ),

            "query_orders": (

                {"name": "query_orders", "description": "查询当前用户的订单", "parameters": {"type": "object", "properties": {}}},

                query_orders,

            ),

            "cancel_order": (

                {"name": "cancel_order", "description": "取消指定订单", "parameters": {

                    "type": "object",

                    "properties": {"order_id": {"type": "string"}},

                    "required": ["order_id"],

                }}, cancel_order,

            ),

        }

        self.loop = AgentLoop(

            llm, tools, trace,

            system_prompt=prompts["trade_agent"],

            max_iterations=settings.sub_agent_max_iterations,

            agent_name="trade",

        )



    async def run(self, ctx: RequestContext, message: str, shopping: ShoppingContext) -> AgentResult:

        token = _shopping_ctx.set(shopping)

        try:

            extra = f"\n买家：{shopping.buyer_name}，目的地：{shopping.shipping_country}\n{shopping.preferences_summary}"

            return await self.loop.run(session_id=ctx.session_id, user_message=message, extra_system=extra)

        finally:

            _shopping_ctx.reset(token)

