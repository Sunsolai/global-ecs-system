"""跨境下单用例：汇率 / 关税 / 运费 / 库存 / 幂等."""





import uuid  # 导入 UUID



from app.contexts.advisory.domain.address import ShippingAddress  # 导入收货地址

from app.contexts.advisory.domain.exchange import convert_money  # 导入汇率换算

from app.contexts.advisory.domain.order import Order, OrderStatus  # 导入订单

from app.contexts.advisory.domain.order_line import OrderLine  # 导入明细行

from app.contexts.advisory.domain.ports import CartRepository, OrderRepository, ProductCatalogPort  # 导入端口

from app.contexts.advisory.domain.product import Money  # 导入金额

from app.contexts.advisory.domain.shipping import calculate_shipping  # 导入运费计算

from app.contexts.advisory.domain.tariff import TariffPolicy  # 导入关税策略

from app.infra.context import RequestContext  # 导入请求上下文





# 跨境结账用例：整合关税、运费、库存与幂等

class CheckoutUseCase:

    # 注入订单仓储、购物车仓储与商品目录

    def __init__(

        self,

        orders: OrderRepository,

        carts: CartRepository,

        catalog: ProductCatalogPort,

    ) -> None:

        self.orders = orders  # 订单仓储

        self.carts = carts  # 购物车仓储

        self.catalog = catalog  # 商品目录



    # 从购物车结账（含幂等键）

    async def checkout_cart(

        self,

        ctx: RequestContext,

        *,

        idempotency_key: str | None = None,

        address: ShippingAddress | None = None,

    ) -> Order:

        if idempotency_key:  # 幂等检查

            existing = await self.orders.find_by_idempotency_key(ctx.tenant_id, idempotency_key)

            if existing:  # 已存在则直接返回

                return existing

        cart = await self.carts.load_cart(ctx.tenant_id, ctx.user_id)  # 加载购物车

        if not cart.lines:  # 空购物车

            raise ValueError("cart is empty")

        lines = [

            OrderLine(

                sku_id=line.sku_id,

                product_id=line.product_id,

                title=line.title,

                quantity=line.quantity,

                unit_price=line.unit_price,

                currency=line.currency,

            )

            for line in cart.lines

        ]

        order = await self._create_order(ctx, lines, idempotency_key=idempotency_key, address=address)  # 创建订单

        cart.clear()  # 清空购物车

        await self.carts.save_cart(ctx.tenant_id, cart)  # 持久化空购物车

        return order



    # 单商品快速下单（兼容旧 create_order 工具）

    async def checkout_single(

        self,

        ctx: RequestContext,

        *,

        product_id: str,

        product_title: str = "",

        amount: float = 0.0,

        quantity: int = 1,

        idempotency_key: str | None = None,

        address: ShippingAddress | None = None,

    ) -> Order:

        if idempotency_key:  # 幂等检查

            existing = await self.orders.find_by_idempotency_key(ctx.tenant_id, idempotency_key)

            if existing:

                return existing

        sku = self.catalog.default_sku(product_id)  # 默认 SKU

        if sku is None:

            raise ValueError(f"product not found: {product_id}")

        unit_price = amount if amount > 0 else sku.price.amount  # 金额优先用传入值

        lines = [

            OrderLine(

                sku_id=sku.id,

                product_id=product_id,

                title=product_title or sku.title,

                quantity=max(1, quantity),

                unit_price=unit_price,

                currency=ctx.currency,

            )

        ]

        return await self._create_order(ctx, lines, idempotency_key=idempotency_key, address=address)



    # 内部：创建订单并计算费用

    async def _create_order(

        self,

        ctx: RequestContext,

        lines: list[OrderLine],

        *,

        idempotency_key: str | None,

        address: ShippingAddress | None,

    ) -> Order:

        for line in lines:  # 逐行扣库存

            if not self.catalog.reserve_stock(line.sku_id, line.quantity):

                raise ValueError(f"insufficient stock for sku: {line.sku_id}")

        subtotal = round(sum(line.line_total for line in lines), 4)  # 商品小计

        dest_country = (address.country if address else ctx.shipping_country).upper()  # 目的地

        from app.infra.industry import get_active_industry  # 延迟导入避免循环依赖

        category = get_active_industry().default_category  # 从行业包读取默认分类

        policy = TariffPolicy.lookup(dest_country, category)  # 查关税策略

        subtotal_money = convert_money(Money(subtotal, ctx.currency), ctx.currency)  # 统一到结算币种

        tariff_amount = policy.calculate_duty(subtotal_money.amount)  # 关税

        shipping = calculate_shipping(country=dest_country, item_count=sum(l.quantity for l in lines), currency=ctx.currency)

        shipping_amount = shipping.amount  # 运费数值

        total = round(subtotal + tariff_amount + shipping_amount, 4)  # 应付总额

        first = lines[0]  # 主商品行（兼容旧字段）

        order = Order(

            id=f"ord_{uuid.uuid4().hex[:10]}",

            user_id=ctx.user_id,

            product_id=first.product_id,

            product_title=first.title,

            amount=total,

            currency=ctx.currency,

            lines=lines,

            shipping_address=address,

            subtotal=subtotal,

            tariff_amount=tariff_amount,

            shipping_amount=shipping_amount,

            total=total,

            idempotency_key=idempotency_key,

            customs_status="pending",

            logistics_status="pending",

            tariff_note=policy.note,

        )

        await self.orders.save_order(ctx.tenant_id, order)  # 持久化

        return order



    # 查询订单

    async def query_orders(self, ctx: RequestContext) -> list[Order]:

        return await self.orders.list_orders(ctx.tenant_id, ctx.user_id)



    # 取消订单并回补库存

    async def cancel_order(self, ctx: RequestContext, order_id: str) -> Order:

        orders = await self.orders.list_orders(ctx.tenant_id, ctx.user_id)

        order = next((o for o in orders if o.id == order_id), None)

        if not order:

            raise ValueError(f"order not found: {order_id}")

        order.transition(OrderStatus.CANCELLED)

        for line in order.lines:  # 回补库存

            self.catalog.release_stock(line.sku_id, line.quantity)

        await self.orders.save_order(ctx.tenant_id, order)

        return order

