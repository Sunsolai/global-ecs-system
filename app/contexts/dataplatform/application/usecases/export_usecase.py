"""数据集导出用例 - 为考核与微调上下文提供 JSON 数据集."""



import json  # 导入 JSON 序列化



from app.contexts.dataplatform.domain.data_layer import DataLayer  # 导入数据分层枚举

from app.contexts.dataplatform.domain.ports import DataRecordRepository  # 导入记录仓储端口

from app.infra.context import RequestContext  # 导入请求上下文





# 数据集导出用例：按层导出 JSON，供 assessment / finetune 消费

class ExportUseCase:

    # 注入记录仓储

    def __init__(self, records: DataRecordRepository) -> None:

        self.records = records  # 记录仓储



    # 导出指定层的 JSON 数据集字符串

    async def export_json(self, ctx: RequestContext, layer: DataLayer) -> str:

        records = await self.records.list_records(ctx.tenant_id, layer)  # 按租户与层加载

        payload = {

            "tenant_id": ctx.tenant_id,  # 租户

            "layer": layer.value,  # 层名

            "count": len(records),  # 条数

            "records": [item.to_dict() for item in records],  # 记录列表

        }

        return json.dumps(payload, ensure_ascii=False, indent=2)  # 序列化下载正文



    # 导出指定层的结构化摘要（不含完整 records，供 API 预览）

    async def export_summary(self, ctx: RequestContext, layer: DataLayer) -> dict:

        records = await self.records.list_records(ctx.tenant_id, layer)  # 加载记录

        type_counts: dict[str, int] = {}  # 类型计数

        for rec in records:  # 统计各类型

            type_counts[rec.record_type] = type_counts.get(rec.record_type, 0) + 1



        return {

            "tenant_id": ctx.tenant_id,  # 租户

            "layer": layer.value,  # 层名

            "count": len(records),  # 总条数

            "type_counts": type_counts,  # 类型分布

        }



    # 解析层名称为枚举，非法时抛出 ValueError

    @staticmethod

    def parse_layer(layer_name: str) -> DataLayer:

        normalized = layer_name.strip().lower()  # 标准化

        try:

            return DataLayer(normalized)  # 转为枚举

        except ValueError as exc:

            valid = ", ".join(item.value for item in DataLayer)  # 合法值列表

            raise ValueError(f"invalid layer '{layer_name}', expected one of: {valid}") from exc

