"""知识平台上下文 - JSON 文件仓储实现."""





import json  # 导入 JSON 序列化

from dataclasses import asdict  # 导入 dataclass 转字典

from pathlib import Path  # 导入路径处理



from app.contexts.knowledge.domain.asset import AssetModality, AssetReviewStatus, KnowledgeAsset  # 导入领域实体





# 默认存储根目录

DEFAULT_STORE_ROOT = Path("data/knowledge_assets")  # 知识资产文件根路径





# 将领域实体序列化为可 JSON 存储的字典

def _asset_to_dict(asset: KnowledgeAsset) -> dict:

    data = asdict(asset)  # dataclass 转字典

    data["modality"] = asset.modality.value  # 枚举转字符串

    data["review_status"] = asset.review_status.value  # 枚举转字符串

    return data  # 返回可序列化字典





# 从 JSON 字典反序列化为领域实体

def _asset_from_dict(data: dict) -> KnowledgeAsset:

    return KnowledgeAsset(  # 重建实体

        id=data["id"],

        title=data["title"],

        modality=AssetModality(data["modality"]),

        content_uri=data["content_uri"],

        metadata=data.get("metadata", {}),

        version=data.get("version", 1),

        review_status=AssetReviewStatus(data.get("review_status", "draft")),

        vector_id=data.get("vector_id"),

        tenant_id=data.get("tenant_id", "default"),

        created_at=data.get("created_at", ""),

        updated_at=data.get("updated_at", ""),

    )





# 基于 JSON 文件的知识资产仓储

class JsonFileAssetRepository:

    """将知识资产元数据持久化到 data/knowledge_assets/."""





    def __init__(self, root: Path | None = None) -> None:

        self._root = root or DEFAULT_STORE_ROOT  # 存储根目录

        self._root.mkdir(parents=True, exist_ok=True)  # 确保目录存在





    # 资产 JSON 文件路径

    def _path_for(self, asset_id: str) -> Path:

        return self._root / f"{asset_id}.json"  # 一资产一文件





    # 保存或更新资产

    async def save(self, asset: KnowledgeAsset) -> None:

        path = self._path_for(asset.id)  # 目标文件

        path.write_text(json.dumps(_asset_to_dict(asset), ensure_ascii=False, indent=2), encoding="utf-8")  # 写入 JSON





    # 按 ID 查询

    async def get_by_id(self, asset_id: str, tenant_id: str | None = None) -> KnowledgeAsset | None:

        path = self._path_for(asset_id)  # 目标文件

        if not path.exists():

            return None  # 不存在

        asset = _asset_from_dict(json.loads(path.read_text(encoding="utf-8")))  # 反序列化

        if tenant_id is not None and asset.tenant_id != tenant_id:  # 租户不匹配

            return None

        return asset





    # 列出全部资产

    async def list_all(self, modality: str | None = None, tenant_id: str | None = None) -> list[KnowledgeAsset]:

        assets: list[KnowledgeAsset] = []  # 结果列表

        for path in sorted(self._root.glob("*.json")):  # 遍历 JSON 文件

            data = json.loads(path.read_text(encoding="utf-8"))  # 读取

            asset = _asset_from_dict(data)  # 反序列化

            if tenant_id is not None and asset.tenant_id != tenant_id:  # 租户过滤

                continue

            if modality is None or asset.modality.value == modality:

                assets.append(asset)  # 模态过滤后追加

        return assets  # 返回列表
