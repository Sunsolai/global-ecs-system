"""数据管道用例 - 多源接入、清洗、质量评分与分层建模."""



import uuid  # 导入 UUID 生成

from datetime import datetime, timezone  # 导入时间工具



from app.contexts.dataplatform.domain.data_layer import DataLayer  # 导入数据分层枚举

from app.contexts.dataplatform.domain.data_record import DataRecord  # 导入数据记录实体

from app.contexts.dataplatform.domain.data_source import DataSource  # 导入数据源实体

from app.contexts.dataplatform.domain.ports import (  # 导入领域出站端口

    DataRecordRepository,

    DataSourceRepository,

    QualityScorerPort,

)

from app.infra.context import RequestContext  # 导入请求上下文





# 数据管道用例：接入 → 清洗 → 评分 → ODS/DWD/DWS 分层

class PipelineUseCase:

    # 注入数据源仓储、记录仓储与质量评分端口

    def __init__(

        self,

        sources: DataSourceRepository,

        records: DataRecordRepository,

        scorer: QualityScorerPort,

    ) -> None:

        self.sources = sources  # 数据源仓储

        self.records = records  # 记录仓储

        self.scorer = scorer  # 质量评分器



    # 多源接入：注册数据源并写入 ODS 原始层

    async def ingest(

        self,

        ctx: RequestContext,

        *,

        source_name: str,

        source_type: str,

        payloads: list[dict],

        config: dict | None = None,

    ) -> dict:

        source_id = f"src_{uuid.uuid4().hex[:10]}"  # 生成数据源 ID

        source = DataSource(

            id=source_id,  # 数据源 ID

            name=source_name,  # 名称

            source_type=source_type,  # 类型

            tenant_id=ctx.tenant_id,  # 租户

            config=config or {},  # 配置

        )

        await self.sources.save_source(source)  # 持久化数据源



        now = datetime.now(timezone.utc).isoformat()  # 当前时间

        ods_records: list[DataRecord] = []  # ODS 记录列表

        for idx, payload in enumerate(payloads):  # 遍历原始载荷

            record_type = payload.get("_type", "generic")  # 可选类型标记

            clean_payload = {k: v for k, v in payload.items() if not k.startswith("_")}  # 去掉内部字段

            ods_records.append(

                DataRecord(

                    id=f"rec_{uuid.uuid4().hex[:12]}",  # 记录 ID

                    source_id=source_id,  # 来源

                    layer=DataLayer.ODS,  # ODS 层

                    tenant_id=ctx.tenant_id,  # 租户

                    payload=clean_payload,  # 原始载荷

                    record_type=record_type,  # 类型

                    created_at=now,  # 时间戳

                )

            )



        await self.records.append_records(ctx.tenant_id, DataLayer.ODS, ods_records)  # 写入 ODS



        return {

            "source_id": source_id,  # 数据源 ID

            "ingested": len(ods_records),  # 接入条数

            "layer": DataLayer.ODS.value,  # 目标层

        }



    # 运行完整清洗管道：ODS → DWD → DWS，并计算质量分

    async def run_pipeline(self, ctx: RequestContext) -> dict:

        ods_records = await self.records.list_records(ctx.tenant_id, DataLayer.ODS)  # 读取 ODS

        if not ods_records:  # 无原始数据

            return {"status": "skipped", "reason": "no_ods_records", "layers": {}}  # 跳过



        now = datetime.now(timezone.utc).isoformat()  # 管道运行时间

        dwd_records: list[DataRecord] = []  # DWD 输出

        for rec in ods_records:  # 逐条清洗

            cleaned = self._clean_payload(rec)  # 清洗载荷

            quality = self.scorer.score(rec)  # 对原始记录评分

            dwd_records.append(

                DataRecord(

                    id=f"dwd_{rec.id}",  # DWD 记录 ID

                    source_id=rec.source_id,  # 来源

                    layer=DataLayer.DWD,  # DWD 层

                    tenant_id=ctx.tenant_id,  # 租户

                    payload=cleaned,  # 清洗后载荷

                    record_type=rec.record_type,  # 类型

                    quality=quality,  # 质量分

                    parent_id=rec.id,  # 血缘指向 ODS 记录

                    created_at=now,  # 时间戳

                )

            )



        await self.records.clear_layer(ctx.tenant_id, DataLayer.DWD)  # 清空旧 DWD

        await self.records.append_records(ctx.tenant_id, DataLayer.DWD, dwd_records)  # 写入 DWD



        dws_records = self._aggregate_dws(ctx.tenant_id, dwd_records, now)  # 聚合 DWS

        await self.records.clear_layer(ctx.tenant_id, DataLayer.DWS)  # 清空旧 DWS

        await self.records.append_records(ctx.tenant_id, DataLayer.DWS, dws_records)  # 写入 DWS



        avg_quality = round(

            sum(r.quality.total for r in dwd_records if r.quality) / max(len(dwd_records), 1),

            2,

        )  # 平均质量分



        return {

            "status": "ok",  # 运行状态

            "layers": {

                "ods": len(ods_records),  # ODS 条数

                "dwd": len(dwd_records),  # DWD 条数

                "dws": len(dws_records),  # DWS 条数

            },

            "avg_quality": avg_quality,  # 平均质量分

        }



    # 清洗单条载荷：去空值、标准化字段名

    @staticmethod

    def _clean_payload(record: DataRecord) -> dict:

        payload = record.payload  # 原始载荷

        if not isinstance(payload, dict):  # 非字典

            return {"raw": str(payload)}  # 包装为 raw



        cleaned: dict = {}  # 清洗结果

        for key, value in payload.items():  # 遍历字段

            if value is None:  # 空值跳过

                continue

            if isinstance(value, str):  # 字符串去首尾空白

                value = value.strip()

                if not value:  # 空白字符串跳过

                    continue

            cleaned[key.strip().lower()] = value  # 键名小写标准化



        cleaned["_record_type"] = record.record_type  # 保留类型标记

        cleaned["_source_id"] = record.source_id  # 保留来源

        return cleaned  # 返回清洗结果



    # 聚合 DWS 宽表：按 record_type 汇总计数与平均质量

    @staticmethod

    def _aggregate_dws(tenant_id: str, dwd_records: list[DataRecord], now: str) -> list[DataRecord]:

        buckets: dict[str, dict] = {}  # 分桶统计



        for rec in dwd_records:  # 遍历 DWD

            bucket = buckets.setdefault(

                rec.record_type,

                {"count": 0, "quality_sum": 0.0, "source_ids": set()},  # 初始化桶

            )

            bucket["count"] += 1  # 计数加一

            if rec.quality:  # 有质量分

                bucket["quality_sum"] += rec.quality.total  # 累加

            bucket["source_ids"].add(rec.source_id)  # 记录来源



        dws_records: list[DataRecord] = []  # DWS 输出

        for record_type, stats in buckets.items():  # 每个类型一条汇总

            avg_q = round(stats["quality_sum"] / max(stats["count"], 1), 2)  # 平均质量

            dws_records.append(

                DataRecord(

                    id=f"dws_{record_type}_{uuid.uuid4().hex[:8]}",  # 汇总 ID

                    source_id="aggregate",  # 聚合来源

                    layer=DataLayer.DWS,  # DWS 层

                    tenant_id=tenant_id,  # 租户

                    payload={

                        "record_type": record_type,  # 类型

                        "count": stats["count"],  # 条数

                        "avg_quality": avg_q,  # 平均质量

                        "source_ids": sorted(stats["source_ids"]),  # 来源列表

                    },

                    record_type="aggregate",  # 汇总类型

                    created_at=now,  # 时间戳

                )

            )



        return dws_records  # 返回 DWS 记录

