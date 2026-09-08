"""合成数据用例 - 批量生成对话与商品样本（可配置数量）."""



import uuid  # 导入 UUID 生成



from app.contexts.dataplatform.domain.data_layer import DataLayer  # 导入数据分层枚举

from app.contexts.dataplatform.domain.data_source import DataSource  # 导入数据源实体

from app.contexts.dataplatform.domain.ports import (  # 导入领域出站端口

    DataRecordRepository,

    DataSourceRepository,

    DataSynthesizerPort,

)

from app.infra.context import RequestContext  # 导入请求上下文





# 合成数据用例：生成对话/商品数据并写入 ODS

class SynthesizeUseCase:

    # 注入数据源仓储、记录仓储与合成器端口

    def __init__(

        self,

        sources: DataSourceRepository,

        records: DataRecordRepository,

        synthesizer: DataSynthesizerPort,

    ) -> None:

        self.sources = sources  # 数据源仓储

        self.records = records  # 记录仓储

        self.synthesizer = synthesizer  # 合成器



    # 批量生成合成数据并持久化到 ODS

    async def execute(

        self,

        ctx: RequestContext,

        *,

        count: int = 100,

        record_type: str = "dialogue",

    ) -> dict:

        source_id = "synthetic"  # 固定合成源 ID

        existing = await self.sources.get_source(ctx.tenant_id, source_id)  # 查找合成源

        if not existing:  # 首次使用时注册

            await self.sources.save_source(

                DataSource(

                    id=source_id,  # 合成源 ID

                    name="合成数据生成器",  # 名称

                    source_type="mock",  # mock 类型

                    tenant_id=ctx.tenant_id,  # 租户

                    config={"mode": "mock"},  # 配置

                )

            )



        generated = self.synthesizer.generate(  # 调用合成器

            tenant_id=ctx.tenant_id,

            source_id=source_id,

            count=count,

            record_type=record_type,

        )



        await self.records.append_records(ctx.tenant_id, DataLayer.ODS, generated)  # 写入 ODS



        return {

            "source_id": source_id,  # 数据源

            "generated": len(generated),  # 生成条数

            "record_type": record_type,  # 记录类型

            "layer": DataLayer.ODS.value,  # 目标层

            "sample_id": generated[0].id if generated else None,  # 首条样本 ID 供调试

        }

