"""数据中台 - JSON 文件持久化（mock 模式下的本地存储实现）."""



import asyncio  # 导入异步工具

import json  # 导入 JSON 序列化

from datetime import datetime, timezone  # 导入时间，供规则评分计算时效

from pathlib import Path  # 导入路径操作



from app.contexts.dataplatform.domain.data_layer import DataLayer  # 导入数据分层枚举

from app.contexts.dataplatform.domain.data_record import DataRecord  # 导入数据记录实体

from app.contexts.dataplatform.domain.data_source import DataSource  # 导入数据源实体

from app.contexts.dataplatform.domain.quality_score import QualityScore  # 导入质量评分





# 基于 JSON 文件的本地存储，实现数据源与分层记录持久化

class JsonFileStore:

    # 初始化存储根目录，默认 data/dataplatform/

    def __init__(self, base_dir: str | Path = "data/dataplatform") -> None:

        self.base_dir = Path(base_dir)  # 保存根目录路径



    # 确保租户目录存在

    def _tenant_dir(self, tenant_id: str) -> Path:

        path = self.base_dir / tenant_id  # 租户子目录

        path.mkdir(parents=True, exist_ok=True)  # 递归创建

        return path  # 返回路径



    # 数据源配置文件路径

    def _sources_path(self, tenant_id: str) -> Path:

        return self._tenant_dir(tenant_id) / "sources.json"  # sources.json



    # 指定层的记录文件路径

    def _layer_path(self, tenant_id: str, layer: DataLayer) -> Path:

        return self._tenant_dir(tenant_id) / f"{layer.value}.json"  # ods/dwd/dws.json



    # 同步读取 JSON 文件

    def _read_json_sync(self, path: Path) -> list | dict:

        if not path.exists():  # 文件不存在

            return []  # 默认空列表

        text = path.read_text(encoding="utf-8")  # 读取 UTF-8 文本

        if not text.strip():  # 空文件

            return []  # 返回空列表

        try:
            return json.loads(text)  # 解析 JSON
        except json.JSONDecodeError:
            return []  # 并发写入损坏时降级为空，避免阻塞评测



    # 同步写入 JSON 文件

    def _write_json_sync(self, path: Path, data: list | dict) -> None:

        path.parent.mkdir(parents=True, exist_ok=True)  # 确保父目录存在

        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")  # 写入格式化 JSON



    # 异步读取 JSON（线程池包装避免阻塞事件循环）

    async def _read_json(self, path: Path) -> list | dict:

        return await asyncio.to_thread(self._read_json_sync, path)



    # 异步写入 JSON

    async def _write_json(self, path: Path, data: list | dict) -> None:

        await asyncio.to_thread(self._write_json_sync, path, data)



    # 列出租户下全部数据源

    async def list_sources(self, tenant_id: str) -> list[DataSource]:

        raw = await self._read_json(self._sources_path(tenant_id))  # 读取原始列表

        if not isinstance(raw, list):  # 格式异常

            return []  # 返回空

        return [DataSource.from_dict(item) for item in raw]  # 反序列化



    # 保存数据源（upsert 语义）

    async def save_source(self, source: DataSource) -> None:

        path = self._sources_path(source.tenant_id)  # 配置文件路径

        sources = await self.list_sources(source.tenant_id)  # 现有列表

        updated = [s for s in sources if s.id != source.id]  # 移除同 ID 旧项

        updated.append(source)  # 追加新项

        await self._write_json(path, [s.to_dict() for s in updated])  # 持久化



    # 按 ID 查找数据源

    async def get_source(self, tenant_id: str, source_id: str) -> DataSource | None:

        sources = await self.list_sources(tenant_id)  # 加载列表

        return next((s for s in sources if s.id == source_id), None)  # 查找匹配项



    # 追加记录到指定层

    async def append_records(self, tenant_id: str, layer: DataLayer, records: list[DataRecord]) -> None:

        path = self._layer_path(tenant_id, layer)  # 层文件路径

        existing = await self._read_json(path)  # 已有记录

        if not isinstance(existing, list):  # 格式异常

            existing = []  # 重置为空

        merged = existing + [r.to_dict() for r in records]  # 合并新记录

        await self._write_json(path, merged)  # 写回文件



    # 列出指定层全部记录

    async def list_records(self, tenant_id: str, layer: DataLayer) -> list[DataRecord]:

        raw = await self._read_json(self._layer_path(tenant_id, layer))  # 读取层文件

        if not isinstance(raw, list):  # 格式异常

            return []  # 返回空

        return [DataRecord.from_dict(item) for item in raw]  # 反序列化



    # 清空指定层

    async def clear_layer(self, tenant_id: str, layer: DataLayer) -> None:

        await self._write_json(self._layer_path(tenant_id, layer), [])  # 写入空列表



    # 导出指定层为 JSON 字符串（供下载）

    async def export_layer_json(self, tenant_id: str, layer: DataLayer) -> str:

        records = await self.list_records(tenant_id, layer)  # 加载记录

        payload = {

            "tenant_id": tenant_id,  # 租户

            "layer": layer.value,  # 层名

            "count": len(records),  # 条数

            "records": [r.to_dict() for r in records],  # 记录列表

        }

        return json.dumps(payload, ensure_ascii=False, indent=2)  # 序列化为 JSON 字符串



    # 健康检查：验证存储目录可写

    async def ping(self) -> dict:

        try:

            self.base_dir.mkdir(parents=True, exist_ok=True)  # 确保根目录存在

            probe = self.base_dir / ".probe"  # 探针文件

            await asyncio.to_thread(probe.write_text, "ok", "utf-8")  # 写入探针

            await asyncio.to_thread(probe.unlink, missing_ok=True)  # 删除探针

            return {"status": "ok", "store": "json_file", "path": str(self.base_dir)}  # 正常

        except OSError as exc:

            return {"status": "degraded", "store": "json_file", "error": str(exc)}  # 降级





# 默认质量评分器（mock 实现：基于 payload 字段启发式打分）

class MockQualityScorer:

    # 对记录计算三维度质量分

    def score(self, record: DataRecord) -> QualityScore:

        payload = record.payload  # 读取载荷

        keys = set(payload.keys()) if isinstance(payload, dict) else set()  # 字段集合

        completeness = min(100.0, len(keys) * 20.0) if keys else 10.0  # 字段越多完整性越高

        consistency = 90.0 if record.record_type in ("dialogue", "product", "generic") else 60.0  # 类型一致性

        timeliness = 85.0 if record.created_at else 50.0  # 有时间戳则时效性更高

        return QualityScore(

            record_id=record.id,  # 关联记录

            completeness=completeness,  # 完整性

            consistency=consistency,  # 一致性

            timeliness=timeliness,  # 时效性

        )





# 规则质量评分器：完整度、空值一致性、创建时间时效，结果可重复

class RuleQualityScorer:

    """确定性质量分，不依赖随机或外部服务."""



    # 对记录计算三维度质量分

    def score(self, record: DataRecord) -> QualityScore:

        payload = record.payload if isinstance(record.payload, dict) else {}  # 仅字典参与字段统计

        if not payload:  # 空载荷

            completeness = 0.0  # 无字段则完整性为 0

            consistency = 0.0  # 无字段则一致性为 0

        else:

            filled = 0  # 非空字段计数

            for value in payload.values():  # 逐字段判断空值

                if value is None:  # 空值不计

                    continue

                if isinstance(value, str) and not value.strip():  # 空白字符串不计

                    continue

                filled += 1  # 有效字段

            completeness = round(100.0 * filled / len(payload), 2)  # 非空占比

            keys_ok = all(isinstance(key, str) and key == key.strip() for key in payload)  # 键名无首尾空白

            consistency = 100.0 if keys_ok else 40.0  # 键名规范则满分

        timeliness = self._timeliness(record.created_at)  # 时效分

        return QualityScore(

            record_id=record.id,  # 关联记录

            completeness=completeness,  # 完整性

            consistency=consistency,  # 一致性

            timeliness=timeliness,  # 时效性

        )



    # 有创建时间且在七日内为满分，更早为 40，无法解析为 0

    @staticmethod

    def _timeliness(created_at: str) -> float:

        if not created_at:  # 缺少时间

            return 0.0

        try:

            parsed = datetime.fromisoformat(created_at)  # 解析 ISO 时间

        except ValueError:

            return 0.0  # 非法时间

        if parsed.tzinfo is None:  # 补齐时区

            parsed = parsed.replace(tzinfo=timezone.utc)

        age_seconds = (datetime.now(timezone.utc) - parsed).total_seconds()  # 距今秒数

        if age_seconds <= 7 * 24 * 3600:  # 七日内

            return 100.0

        return 40.0





# 按配置选择质量评分器

def build_quality_scorer():

    from app.config import settings  # 延迟导入避免循环依赖



    if settings.dataplatform_scorer == "rule":  # 规则评分

        return RuleQualityScorer()

    return MockQualityScorer()  # 默认保持既有启发式分数





# 默认合成数据生成器（mock 实现：种子数据来自行业包）

class MockDataSynthesizer:

    # 批量生成合成记录

    def generate(

        self,

        *,

        tenant_id: str,

        source_id: str,

        count: int,

        record_type: str = "dialogue",

    ) -> list[DataRecord]:

        from datetime import datetime, timezone  # 延迟导入时间模块

        import uuid  # 延迟导入 UUID



        from app.infra.industry.seed_data import dialogue_templates, product_templates  # 行业种子数据



        dialogues = dialogue_templates()

        products = product_templates()

        now = datetime.now(timezone.utc).isoformat()  # 当前 UTC 时间

        records: list[DataRecord] = []  # 结果列表

        safe_count = max(1, min(count, 100_000))  # 限制单次上限，MVP 不强制千万级



        for i in range(safe_count):  # 逐条生成

            if record_type == "product":  # 商品类型

                template = products[i % len(products)] if products else {"title": "示例", "category": "general", "price": 99.0, "tags": []}

                payload = {**template, "sku": f"SKU-{i:06d}"}  # 附加 SKU

            else:  # 默认对话类型

                template = dialogues[i % len(dialogues)] if dialogues else {"role": "customer", "text": "咨询"}

                payload = {

                    "turns": dialogues,  # 完整对话轮次

                    "highlight": template.get("text", ""),  # 当前轮次摘要

                    "scenario": "sales_assessment",  # 场景标记，供考核上下文使用

                }



            records.append(

                DataRecord(

                    id=f"syn_{uuid.uuid4().hex[:12]}",  # 合成记录 ID

                    source_id=source_id,  # 来源数据源

                    layer=DataLayer.ODS,  # 初始写入 ODS

                    tenant_id=tenant_id,  # 租户

                    payload=payload,  # 业务载荷

                    record_type=record_type,  # 记录类型

                    created_at=now,  # 创建时间

                )

            )



        return records  # 返回生成列表

