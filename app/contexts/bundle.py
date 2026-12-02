"""限界上下文仓储装配：sql 与 json 可切换."""



from dataclasses import dataclass  # 导入数据类



from app.config import settings  # 导入配置

from app.contexts.assessment.infrastructure.file_store import JsonSessionRepository  # JSON 考核仓储

from app.contexts.assessment.infrastructure.persistence.repositories import SqlAssessmentSessionRepository  # SQL 考核仓储

from app.contexts.creative.infrastructure.copy_store import JsonCopyRepository  # JSON 文案仓储

from app.contexts.creative.infrastructure.persistence.repositories import SqlCopyRepository  # SQL 文案仓储

from app.contexts.dataplatform.application.usecases.export_usecase import ExportUseCase  # 导出用例

from app.contexts.dataplatform.application.usecases.pipeline_usecase import PipelineUseCase  # 管道用例

from app.contexts.dataplatform.application.usecases.synthesize_usecase import SynthesizeUseCase  # 合成用例

from app.contexts.dataplatform.infrastructure.file_store import (  # JSON 存储与合成器

    JsonFileStore,

    MockDataSynthesizer,

    build_quality_scorer,

)

from app.contexts.dataplatform.infrastructure.persistence.repositories import (  # SQL 数据中台仓储

    SqlDataRecordRepository,

    SqlDataSourceRepository,

)

from app.contexts.finetune.infrastructure.mock_trainer import JsonDatasetRepository, JsonJobRepository  # JSON 微调仓储

from app.contexts.finetune.infrastructure.persistence.repositories import (  # SQL 微调仓储

    SqlDatasetRepository,

    SqlFinetuneJobRepository,

)

from app.contexts.knowledge.infrastructure.file_store import JsonFileAssetRepository  # JSON 知识仓储

from app.contexts.knowledge.infrastructure.persistence.repositories import SqlKnowledgeAssetRepository  # SQL 知识仓储

from app.contexts.sdd.infrastructure.persistence.repositories import SqlSddRunRepository  # SQL SDD 仓储

from app.contexts.sdd.infrastructure.pipeline_runner import JsonSddRunRepository  # JSON SDD 仓储

from app.contexts.videoclip.infrastructure.file_store import JsonProjectRepository  # JSON 视频仓储

from app.contexts.videoclip.infrastructure.persistence.repositories import SqlVideoProjectRepository  # SQL 视频仓储

from app.infra.jobs.service import PlatformJobService  # 平台任务

from app.infra.persistence.engine import Database  # 数据库门面





# 各上下文仓储与数据中台用例

@dataclass

class ContextBundle:

    dp_sources: object  # 数据源仓储

    dp_records: object  # 记录仓储

    dp_pipeline: PipelineUseCase  # 管道用例

    dp_synthesize: SynthesizeUseCase  # 合成用例

    dp_export: ExportUseCase  # 导出用例

    knowledge: object  # 知识仓储

    creative: object  # 文案仓储

    assessment: object  # 考核仓储

    videoclip: object  # 视频仓储

    finetune_datasets: object  # 数据集仓储

    finetune_jobs: object  # 微调任务仓储

    sdd: object  # SDD 仓储

    jobs: PlatformJobService  # 平台任务





# 按配置装配 sql 或 json 仓储。平台任务始终走 SQL

def build_context_bundle(db: Database) -> ContextBundle:

    root = settings.data_dir  # 文件仓储根目录

    if settings.context_store == "json":  # 文件模式

        store = JsonFileStore(root / "dataplatform")  # 数据中台文件

        sources = store  # 同一存储实现两个端口

        records = store

        knowledge = JsonFileAssetRepository(root / "knowledge_assets")

        creative = JsonCopyRepository(root / "creative_copies")

        assessment = JsonSessionRepository(root / "assessment_sessions")

        videoclip = JsonProjectRepository(root / "videoclip_projects")

        datasets = JsonDatasetRepository(root / "finetune_datasets")

        finetune_jobs = JsonJobRepository(root / "finetune_jobs")

        sdd = JsonSddRunRepository(root / "sdd_runs")

    else:  # 默认 SQL

        sources = SqlDataSourceRepository(db)

        records = SqlDataRecordRepository(db)

        knowledge = SqlKnowledgeAssetRepository(db)

        creative = SqlCopyRepository(db)

        assessment = SqlAssessmentSessionRepository(db)

        videoclip = SqlVideoProjectRepository(db)

        datasets = SqlDatasetRepository(db)

        finetune_jobs = SqlFinetuneJobRepository(db)

        sdd = SqlSddRunRepository(db)

    scorer = build_quality_scorer()  # mock 或 rule

    return ContextBundle(

        dp_sources=sources,

        dp_records=records,

        dp_pipeline=PipelineUseCase(sources, records, scorer),

        dp_synthesize=SynthesizeUseCase(sources, records, MockDataSynthesizer()),

        dp_export=ExportUseCase(records),

        knowledge=knowledge,

        creative=creative,

        assessment=assessment,

        videoclip=videoclip,

        finetune_datasets=datasets,

        finetune_jobs=finetune_jobs,

        sdd=sdd,

        jobs=PlatformJobService(db),

    )
