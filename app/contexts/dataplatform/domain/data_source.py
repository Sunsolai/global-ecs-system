"""领域层 - 数据源实体."""



from dataclasses import dataclass, field  # 导入数据类与字段工厂





# 外部数据源实体：描述接入渠道与配置

@dataclass

class DataSource:

    id: str  # 数据源唯一标识

    name: str  # 数据源名称

    source_type: str  # 接入类型：api / file / mock

    tenant_id: str  # 所属租户

    config: dict = field(default_factory=dict)  # 接入配置（路径、端点等）

    enabled: bool = True  # 是否启用



    # 序列化为字典，便于 JSON 持久化

    def to_dict(self) -> dict:

        return {

            "id": self.id,  # 数据源 ID

            "name": self.name,  # 名称

            "source_type": self.source_type,  # 类型

            "tenant_id": self.tenant_id,  # 租户

            "config": self.config,  # 配置

            "enabled": self.enabled,  # 启用状态

        }



    # 从字典反序列化为实体

    @classmethod

    def from_dict(cls, data: dict) -> "DataSource":

        return cls(

            id=data["id"],  # 读取 ID

            name=data["name"],  # 读取名称

            source_type=data["source_type"],  # 读取类型

            tenant_id=data["tenant_id"],  # 读取租户

            config=data.get("config", {}),  # 读取配置

            enabled=data.get("enabled", True),  # 读取启用状态

        )

