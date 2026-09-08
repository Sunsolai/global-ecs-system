"""商品目录与 SKU 库存（内存实现，数据源来自行业包 catalog/products.json）."""





import json  # 导入 JSON 解析

from pathlib import Path  # 导入路径



from app.contexts.advisory.domain.product import Money, Product, Sku  # 导入商品与 SKU





# 进程内商品目录：加载 JSON 并提供 SKU 库存扣减

class ProductCatalog:

    """从行业包 catalog JSON 加载商品与默认 SKU，支持库存预留."""



    def __init__(self, catalog_path: Path) -> None:

        self._products: dict[str, Product] = {}  # product_id -> Product

        self._skus: dict[str, Sku] = {}  # sku_id -> Sku

        self._load(catalog_path)  # 启动时加载



    # 从 JSON 文件加载商品与默认 SKU

    def _load(self, path: Path) -> None:

        raw = json.loads(path.read_text(encoding="utf-8"))  # 读取商品列表

        for item in raw:  # 逐条构造

            product = Product.from_dict(item)  # 领域商品

            self._products[product.id] = product  # 索引商品

            sku_id = f"{product.id}_default"  # 默认 SKU ID

            stock = int(item.get("stock", 100))  # 库存，默认 100

            self._skus[sku_id] = Sku(

                id=sku_id,

                product_id=product.id,

                title=product.title,

                price=product.price,

                platform=product.platform,

                stock=stock,

            )



    # 按商品 ID 查询商品

    def get_product(self, product_id: str) -> Product | None:

        return self._products.get(product_id)



    # 按 SKU ID 查询 SKU

    def get_sku(self, sku_id: str) -> Sku | None:

        return self._skus.get(sku_id)



    # 获取商品的默认 SKU

    def default_sku(self, product_id: str) -> Sku | None:

        return self._skus.get(f"{product_id}_default")



    # 预留库存（扣减），库存不足返回 False

    def reserve_stock(self, sku_id: str, quantity: int) -> bool:

        sku = self._skus.get(sku_id)  # 查找 SKU

        if sku is None or sku.stock < quantity:  # 不存在或库存不足

            return False

        sku.stock -= quantity  # 扣减库存

        return True



    # 释放库存（取消订单时回滚）

    def release_stock(self, sku_id: str, quantity: int) -> None:

        sku = self._skus.get(sku_id)  # 查找 SKU

        if sku is not None:

            sku.stock += quantity  # 回补库存

