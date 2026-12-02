"""领域层 - 数据记录实体."""



from dataclasses import dataclass, field  # 导入数据类与字段工厂



from app.contexts.dataplatform.domain.data_layer import DataLayer  # 导入数据分层枚举

from app.contexts.dataplatform.domain.quality_score import QualityScore  # 导入质量评分





# 单条数据记录：承载各层 payload 与质量评分

@dataclass

class DataRecord:

    id: str  # 记录唯一标识

    source_id: str  # 来源数据源 ID

    layer: DataLayer  # 所属数据层

    tenant_id: str  # 所属租户

    payload: dict = field(default_factory=dict)  # 业务载荷（对话、商品等）

    record_type: str = "generic"  # 记录类型：dialogue / product / generic

    quality: QualityScore | None = None  # 可选质量评分

    parent_id: str | None = None  # 血缘：DWD 指向来源 ODS 记录

    created_at: str = ""  # 创建时间 ISO 字符串



    # 序列化为字典

    def to_dict(self) -> dict:

        return {

            "id": self.id,  # 记录 ID

            "source_id": self.source_id,  # 数据源 ID

            "layer": self.layer.value,  # 数据层

            "tenant_id": self.tenant_id,  # 租户

            "payload": self.payload,  # 载荷

            "record_type": self.record_type,  # 类型

            "quality": self.quality.to_dict() if self.quality else None,  # 质量分

            "parent_id": self.parent_id,  # 血缘父记录

            "created_at": self.created_at,  # 创建时间

        }



    # 从字典反序列化

    @classmethod

    def from_dict(cls, data: dict) -> "DataRecord":

        quality_raw = data.get("quality")  # 读取质量分原始值

        quality = QualityScore.from_dict(quality_raw) if quality_raw else None  # 反序列化质量分

        return cls(

            id=data["id"],  # 读取 ID

            source_id=data["source_id"],  # 读取数据源

            layer=DataLayer(data["layer"]),  # 读取数据层

            tenant_id=data["tenant_id"],  # 读取租户

            payload=data.get("payload", {}),  # 读取载荷

            record_type=data.get("record_type", "generic"),  # 读取类型

            quality=quality,  # 设置质量分

            parent_id=data.get("parent_id"),  # 读取血缘

            created_at=data.get("created_at", ""),  # 读取时间

        )

