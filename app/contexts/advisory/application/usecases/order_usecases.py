"""订单用例."""



import uuid  # 导入 UUID 生成模块



from app.contexts.advisory.domain.order import Order, OrderStatus  # 导入订单实体与状态枚举

from app.contexts.advisory.domain.ports import OrderRepository  # 导入订单仓储端口（依赖抽象而非实现）

from app.infra.context import RequestContext  # 导入请求上下文





# 订单业务用例：下单、查询、取消

class OrderUseCases:

    # 注入订单仓储端口

    def __init__(self, orders: OrderRepository) -> None:

        self.orders = orders  # 保存仓储端口引用



    # 在当前请求上下文中创建新订单并持久化

    async def place_order(self, ctx: RequestContext, product_id: str, product_title: str, amount: float) -> Order:

        order = Order(

            id=f"ord_{uuid.uuid4().hex[:10]}",  # 生成短 UUID 订单号

            user_id=ctx.user_id,  # 下单用户取自请求上下文

            product_id=product_id,  # 设置商品 ID

            product_title=product_title,  # 设置商品标题快照

            amount=amount,  # 设置订单金额

            currency=ctx.currency,  # 结算币种取自请求上下文

        )

        await self.orders.save_order(ctx.tenant_id, order)  # 按租户持久化订单

        return order  # 返回订单实体



    # 查询当前用户在本租户下的全部订单

    async def query_orders(self, ctx: RequestContext) -> list[Order]:

        return await self.orders.list_orders(ctx.tenant_id, ctx.user_id)  # 委托仓储按租户与用户查询



    # 取消当前用户的指定订单

    async def cancel_order(self, ctx: RequestContext, order_id: str) -> Order:

        orders = await self.orders.list_orders(ctx.tenant_id, ctx.user_id)  # 加载该用户订单

        order = next((o for o in orders if o.id == order_id), None)  # 在其中查找目标订单

        if not order:  # 订单不存在或不属于当前用户

            raise ValueError(f"order not found: {order_id}")  # 抛出未找到异常，同时避免越权取消

        order.transition(OrderStatus.CANCELLED)  # 通过状态机转换为已取消

        await self.orders.save_order(ctx.tenant_id, order)  # 持久化更新后的订单

        return order  # 返回取消后的订单
