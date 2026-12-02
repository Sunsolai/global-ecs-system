"""知识平台上下文 - 应用用例."""





import uuid  # 导入 UUID 生成

from datetime import datetime, timezone  # 导入日期时间与 UTC 时区



from app.contexts.knowledge.domain.asset import AssetModality, AssetReviewStatus, KnowledgeAsset  # 导入领域实体

from app.contexts.knowledge.domain.ports import KnowledgeAssetRepository  # 导入仓储端口





# 创建知识资产用例

class CreateAssetUseCase:

    """创建多模态知识资产并持久化."""





    def __init__(self, repo: KnowledgeAssetRepository) -> None:

        self._repo = repo  # 注入仓储





    # 执行创建

    async def execute(

        self,

        *,

        title: str,

        modality: str,

        content_uri: str,

        metadata: dict | None = None,

        tenant_id: str = "default",

    ) -> KnowledgeAsset:

        asset = KnowledgeAsset(  # 构造新资产

            id=str(uuid.uuid4()),

            title=title,

            modality=AssetModality(modality),

            content_uri=content_uri,

            metadata=metadata or {},

            review_status=AssetReviewStatus.PENDING,  # 新建默认待审核

            tenant_id=tenant_id,

        )

        await self._repo.save(asset)  # 持久化

        return asset  # 返回实体





# 列出知识资产用例

class ListAssetsUseCase:

    """按模态过滤列出全部知识资产."""





    def __init__(self, repo: KnowledgeAssetRepository) -> None:

        self._repo = repo  # 注入仓储





    # 执行列表查询

    async def execute(self, modality: str | None = None, tenant_id: str = "default") -> list[KnowledgeAsset]:

        return await self._repo.list_all(modality=modality, tenant_id=tenant_id)  # 委托仓储





# 审核通过用例

class ApproveAssetUseCase:

    """审核通过指定知识资产."""





    def __init__(self, repo: KnowledgeAssetRepository) -> None:

        self._repo = repo  # 注入仓储





    # 执行审核通过

    async def execute(self, asset_id: str, tenant_id: str = "default") -> KnowledgeAsset:

        asset = await self._repo.get_by_id(asset_id, tenant_id=tenant_id)  # 加载资产

        if asset is None:

            raise ValueError(f"资产不存在: {asset_id}")

        asset.approve()  # 领域方法流转状态

        await self._repo.save(asset)  # 持久化

        return asset  # 返回更新后实体





# 向量化用例（MVP 模拟）

class VectorizeAssetUseCase:

    """对已审核资产执行模拟向量化."""





    def __init__(self, repo: KnowledgeAssetRepository) -> None:

        self._repo = repo  # 注入仓储





    # 执行模拟向量化

    async def execute(self, asset_id: str, tenant_id: str = "default") -> KnowledgeAsset:

        asset = await self._repo.get_by_id(asset_id, tenant_id=tenant_id)  # 加载资产

        if asset is None:

            raise ValueError(f"资产不存在: {asset_id}")

        if asset.review_status.value == "vectorized":  # 已向量化则直接返回

            return asset

        vector_id = f"vec_{asset_id[:8]}_{int(datetime.now(timezone.utc).timestamp())}"  # 模拟向量 ID

        asset.mark_vectorized(vector_id)  # 领域方法标记

        await self._repo.save(asset)  # 持久化

        return asset  # 返回更新后实体
