# SDD 01 — 持久化规格

## 存储切换

`GLOBEX_CONTEXT_STORE=sql` 时，`create_container()` 装配 SQLAlchemy 仓储。`json` 时保留现有文件仓储。表现层通过 `Depends(get_container)` 取仓储，不再使用模块级单例。

会话规则与商品咨询一致：处于工作单元内则加入该事务，否则仓储自开自治事务。

迁移 `0003_context_stores` 的 `down_revision` 为 `0002`。业务表主键为 `(tenant_id, id)`，并带 `created_at` / `updated_at` 审计字段。

## 表

- `dp_sources`：`name`、`source_type`、`config` JSON、`enabled`。索引 `(tenant_id)`。
- `dp_records`：`source_id`、`layer`、`record_type`、`payload` JSON、`quality` JSON、`parent_id`。索引 `(tenant_id, layer)`。
- `kn_assets`：`title`、`modality`、`content_uri`、`metadata` JSON、`version`、`review_status`、`vector_id`。索引 `(tenant_id, review_status)`。
- `cr_copies`：`product_name`、`template`、`brand_tone`、`keywords` JSON、`variants` JSON、`compliance` JSON。
- `as_sessions`：`trainee_id`、`scenario`、`status`、`dialogue` JSON、`report` JSON。索引 `(tenant_id, status)`。
- `vc_projects`：`source_uri`、`title`、`status`、`transcript` JSON、`highlights` JSON、`clips` JSON。索引 `(tenant_id, status)`。
- `ft_datasets`：`name`、`format`、`record_count`、`source_query`、`file_path`。
- `ft_jobs`：`dataset_id`、`base_model`、`lora_rank`、`status`、`metrics` JSON、`ab_compare` JSON、`completed_at`。索引 `(tenant_id, status)`。
- `sdd_runs`：`spec_text`、`status`、`current_stage`、`stage_results` JSON、`completed_at`。索引 `(tenant_id, status)`。
- `platform_jobs`：`topic`、`status`、`payload` JSON、`result` JSON、`error`、`attempts`、`resource_id`。索引 `(tenant_id, status)` 与 `status`。
- `worker_offsets`：主键 `topic`，`last_id`。

微调数据集文件与切片 manifest 仍在磁盘，`file_path` / `clips` 只保存路径。

## 端口

读方法增加可选 `tenant_id`。传入时必须过滤；不传时保持旧调用可运行。写方法使用实体上的 `tenant_id`。

新增列表能力：

- 知识：`list_all(modality, tenant_id)`
- 素材：`CopyRepository.save / get / list_copies`
- 考核：`list_sessions`
- 视频：`list_projects`
- 微调：`list_datasets`、`list_jobs`
- SDD：`list_runs`

## 列表接口

只新增，不改已有成功响应字段。

- `GET /dataplatform/sources`
- `GET /dataplatform/records?layer=ods|dwd|dws`
- `GET /creative/copies`
- `GET /assessment/sessions`
- `GET /videoclip/projects`
- `GET /videoclip/projects/{id}`
- `GET /finetune/datasets`
- `GET /finetune/jobs`
- `GET /sdd/runs`

## 血缘与质量分

ODS 记录 `parent_id` 为空。清洗生成的 DWD 记录 `parent_id` 等于来源 ODS `id`。

质量分仍走 `QualityScorerPort`。默认 `MockQualityScorer`。`GLOBEX_DATAPLATFORM_SCORER=rule` 时使用确定性规则分：完整度、空值一致性、`created_at` 时效。
