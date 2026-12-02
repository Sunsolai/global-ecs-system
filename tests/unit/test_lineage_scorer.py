"""血缘与规则质量分."""



from datetime import datetime, timezone  # 导入时间



from app.contexts.dataplatform.application.usecases.pipeline_usecase import PipelineUseCase  # 导入管道

from app.contexts.dataplatform.domain.data_layer import DataLayer  # 导入数据层

from app.contexts.dataplatform.domain.data_record import DataRecord  # 导入记录

from app.contexts.dataplatform.domain.data_source import DataSource  # 导入数据源

from app.contexts.dataplatform.infrastructure.file_store import RuleQualityScorer  # 导入规则评分

from app.infra.context import RequestContext  # 导入上下文





class _Sources:

    def __init__(self) -> None:

        self.items: list[DataSource] = []



    async def list_sources(self, tenant_id: str) -> list[DataSource]:

        return [item for item in self.items if item.tenant_id == tenant_id]



    async def save_source(self, source: DataSource) -> None:

        self.items = [item for item in self.items if not (item.id == source.id and item.tenant_id == source.tenant_id)]

        self.items.append(source)



    async def get_source(self, tenant_id: str, source_id: str) -> DataSource | None:

        return next((item for item in self.items if item.tenant_id == tenant_id and item.id == source_id), None)





class _Records:

    def __init__(self) -> None:

        self.rows: list[DataRecord] = []



    async def append_records(self, tenant_id: str, layer: DataLayer, records: list[DataRecord]) -> None:

        self.rows.extend(records)



    async def list_records(self, tenant_id: str, layer: DataLayer) -> list[DataRecord]:

        return [item for item in self.rows if item.tenant_id == tenant_id and item.layer == layer]



    async def clear_layer(self, tenant_id: str, layer: DataLayer) -> None:

        self.rows = [item for item in self.rows if not (item.tenant_id == tenant_id and item.layer == layer)]





def test_rule_scorer_is_deterministic() -> None:

    scorer = RuleQualityScorer()

    now = datetime.now(timezone.utc).isoformat()

    full = DataRecord(

        id="r1",

        source_id="s",

        layer=DataLayer.ODS,

        tenant_id="t",

        payload={"name": "背包", "blank": "  "},

        created_at=now,

    )

    first = scorer.score(full)

    second = scorer.score(full)

    assert first.to_dict() == second.to_dict()

    assert first.completeness == 50.0

    assert first.consistency == 100.0

    assert first.timeliness == 100.0

    empty = scorer.score(DataRecord(id="r2", source_id="s", layer=DataLayer.ODS, tenant_id="t", payload={}, created_at=""))

    assert empty.completeness == 0.0

    assert empty.timeliness == 0.0





async def test_dwd_parent_points_at_ods() -> None:

    usecase = PipelineUseCase(_Sources(), _Records(), RuleQualityScorer())

    ctx = RequestContext(tenant_id="tenant-lineage")

    ingested = await usecase.ingest(ctx, source_name="demo", source_type="mock", payloads=[{"sku": "A1", "_type": "product"}])

    assert ingested["ingested"] == 1

    result = await usecase.run_pipeline(ctx)

    assert result["status"] == "ok"

    dwd = await usecase.records.list_records(ctx.tenant_id, DataLayer.DWD)

    ods = await usecase.records.list_records(ctx.tenant_id, DataLayer.ODS)

    assert len(dwd) == 1

    assert dwd[0].parent_id == ods[0].id
