"""数据中台上下文 - 领域出站端口（依赖倒置：应用层只依赖此处抽象）."""



from typing import Protocol, runtime_checkable  # 导入协议类型与运行时检查装饰器



from app.contexts.dataplatform.domain.data_layer import DataLayer  # 导入数据分层枚举

from app.contexts.dataplatform.domain.data_record import DataRecord  # 导入数据记录实体

from app.contexts.dataplatform.domain.data_source import DataSource  # 导入数据源实体





# 数据源仓储端口：管理多源接入配置

@runtime_checkable

class DataSourceRepository(Protocol):

    """数据源仓储端口：按租户读写接入源配置."""



    # 列出指定租户下全部数据源

    async def list_sources(self, tenant_id: str) -> list[DataSource]: ...



    # 保存或更新数据源

    async def save_source(self, source: DataSource) -> None: ...



    # 按 ID 查找数据源

    async def get_source(self, tenant_id: str, source_id: str) -> DataSource | None: ...





# 数据记录仓储端口：按层持久化与查询

@runtime_checkable

class DataRecordRepository(Protocol):

    """数据记录仓储端口：按租户与数据层读写记录."""



    # 追加一批记录到指定层

    async def append_records(self, tenant_id: str, layer: DataLayer, records: list[DataRecord]) -> None: ...



    # 列出指定层的全部记录

    async def list_records(self, tenant_id: str, layer: DataLayer) -> list[DataRecord]: ...



    # 清空指定层（管道重跑时使用）

    async def clear_layer(self, tenant_id: str, layer: DataLayer) -> None: ...





# 数据质量评分端口：对单条记录计算质量分

@runtime_checkable

class QualityScorerPort(Protocol):

    """数据质量评分端口：屏蔽 live / mock 评分实现."""



    # 对记录 payload 计算三维度质量分

    def score(self, record: DataRecord) -> "QualityScore": ...





# 合成数据生成端口：批量生成对话与商品样本

@runtime_checkable

class DataSynthesizerPort(Protocol):

    """合成数据生成端口：屏蔽 live LLM / mock 生成实现."""



    # 生成指定数量的合成记录

    def generate(

        self,

        *,

        tenant_id: str,

        source_id: str,

        count: int,

        record_type: str = "dialogue",

    ) -> list[DataRecord]: ...





# 延迟导入避免循环引用

from app.contexts.dataplatform.domain.quality_score import QualityScore  # noqa: E402

