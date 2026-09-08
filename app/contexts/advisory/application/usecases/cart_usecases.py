"""购物车用例."""





from app.contexts.advisory.domain.cart import Cart, CartLine  # 导入购物车

from app.contexts.advisory.domain.ports import CartRepository, ProductCatalogPort  # 导入端口

from app.infra.context import RequestContext  # 导入请求上下文





# 购物车业务用例

class CartUseCases:

    # 注入购物车仓储与商品目录

    def __init__(self, carts: CartRepository, catalog: ProductCatalogPort) -> None:

        self.carts = carts  # 购物车仓储

        self.catalog = catalog  # 商品目录



    # 添加商品到购物车

    async def add_item(self, ctx: RequestContext, product_id: str, quantity: int = 1) -> Cart:

        sku = self.catalog.default_sku(product_id)  # 获取默认 SKU

        if sku is None:  # 商品不存在

            raise ValueError(f"product not found: {product_id}")

        cart = await self.carts.load_cart(ctx.tenant_id, ctx.user_id)  # 加载购物车

        cart.add_line(

            CartLine(

                sku_id=sku.id,

                product_id=product_id,

                title=sku.title,

                unit_price=sku.price.amount,

                currency=sku.price.currency,

                quantity=max(1, quantity),

            )

        )

        await self.carts.save_cart(ctx.tenant_id, cart)  # 持久化

        return cart  # 返回更新后的购物车



    # 查询当前用户购物车

    async def get_cart(self, ctx: RequestContext) -> Cart:

        return await self.carts.load_cart(ctx.tenant_id, ctx.user_id)



    # 清空购物车

    async def clear_cart(self, ctx: RequestContext) -> Cart:

        cart = await self.carts.load_cart(ctx.tenant_id, ctx.user_id)

        cart.clear()  # 清空行

        await self.carts.save_cart(ctx.tenant_id, cart)  # 持久化

        return cart



    # 从购物车移除指定商品

    async def remove_item(self, ctx: RequestContext, product_id: str) -> Cart:

        cart = await self.carts.load_cart(ctx.tenant_id, ctx.user_id)

        cart.lines = [line for line in cart.lines if line.product_id != product_id]

        await self.carts.save_cart(ctx.tenant_id, cart)

        return cart

