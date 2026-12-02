"""知识平台上下文 - 领域出站端口."""





from typing import Protocol, runtime_checkable  # 导入协议类型与运行时检查装饰器



from app.contexts.knowledge.domain.asset import KnowledgeAsset  # 导入知识资产实体





# 知识资产仓储端口

@runtime_checkable

class KnowledgeAssetRepository(Protocol):

    """知识资产仓储：按 ID 读写与列表查询."""





    # 保存或更新资产

    async def save(self, asset: KnowledgeAsset) -> None: ...





    # 按 ID 查询资产

    async def get_by_id(self, asset_id: str, tenant_id: str | None = None) -> KnowledgeAsset | None: ...





    # 列出全部资产，可按模态过滤

    async def list_all(self, modality: str | None = None, tenant_id: str | None = None) -> list[KnowledgeAsset]: ...
