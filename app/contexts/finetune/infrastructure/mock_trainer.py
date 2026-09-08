"""模型微调上下文 - Mock 数据集构建与 LoRA 训练."""





import json  # 导入 JSON 序列化

import uuid  # 导入 UUID 生成

from dataclasses import asdict  # 导入 dataclass 转字典

from pathlib import Path  # 导入路径处理



from app.contexts.finetune.domain.job import DatasetFormat, FinetuneDataset, FinetuneJob, JobStatus  # 导入实体





DATASET_STORE = Path("data/finetune_datasets")  # 数据集存储

JOB_STORE = Path("data/finetune_jobs")  # 任务存储





# Mock 数据集构建器

class MockDatasetBuilder:

    """模拟从数据中台构建 SFT/DPO 数据集."""





    async def build(

        self,

        *,

        name: str,

        format: str,

        source_query: str,

    ) -> FinetuneDataset:

        fmt = DatasetFormat(format) if format in DatasetFormat._value2member_map_ else DatasetFormat.SFT  # 解析格式

        dataset_id = str(uuid.uuid4())  # 生成 ID

        DATASET_STORE.mkdir(parents=True, exist_ok=True)  # 确保目录

        file_path = DATASET_STORE / f"{dataset_id}.jsonl"  # 输出文件

        from app.infra.industry.seed_data import finetune_samples  # 行业种子数据

        sample_records = finetune_samples() or [

            {"instruction": "解释关税", "output": "关税按商品类别和目的地计算"},

        ]

        file_path.write_text(  # 写入 JSONL

            "\n".join(json.dumps(r, ensure_ascii=False) for r in sample_records),

            encoding="utf-8",

        )

        return FinetuneDataset(  # 返回数据集实体

            id=dataset_id,

            name=name,

            format=fmt,

            record_count=len(sample_records),

            source_query=source_query,

            file_path=str(file_path),

        )





# Mock LoRA 训练编排器

class MockLoRATrainer:

    """模拟 LoRA 微调任务编排与 A/B 对比."""





    async def submit(self, job: FinetuneJob, dataset: FinetuneDataset) -> FinetuneJob:

        job.mark_running()  # 标记运行中

        metrics = {  # 模拟训练指标

            "loss": 0.42,

            "epochs": 3,

            "samples": dataset.record_count,

            "lora_rank": job.lora_rank,

        }

        ab_compare = {  # 模拟 A/B 对比

            "base_model_score": 72.5,

            "finetuned_score": 81.3,

            "delta": 8.8,

            "winner": "finetuned",

        }

        job.mark_completed(metrics, ab_compare)  # 标记完成

        return job  # 返回更新后任务





# JSON 文件数据集仓储

class JsonDatasetRepository:

    """数据集元数据 JSON 持久化."""





    def __init__(self, root: Path | None = None) -> None:

        self._root = root or DATASET_STORE  # 存储根目录

        self._root.mkdir(parents=True, exist_ok=True)  # 确保目录存在





    async def save_dataset(self, dataset: FinetuneDataset) -> None:

        data = asdict(dataset)  # 转字典

        data["format"] = dataset.format.value  # 枚举转字符串

        (self._root / f"{dataset.id}_meta.json").write_text(  # 写入元数据

            json.dumps(data, ensure_ascii=False, indent=2),

            encoding="utf-8",

        )





    async def get_dataset(self, dataset_id: str) -> FinetuneDataset | None:

        path = self._root / f"{dataset_id}_meta.json"  # 元数据文件

        if not path.exists():

            return None  # 不存在

        data = json.loads(path.read_text(encoding="utf-8"))  # 读取 JSON

        return FinetuneDataset(  # 重建实体

            id=data["id"],

            name=data["name"],

            format=DatasetFormat(data["format"]),

            record_count=data["record_count"],

            source_query=data["source_query"],

            file_path=data["file_path"],

            created_at=data.get("created_at", ""),

        )





# JSON 文件任务仓储

class JsonJobRepository:

    """微调任务 JSON 持久化."""





    def __init__(self, root: Path | None = None) -> None:

        self._root = root or JOB_STORE  # 存储根目录

        self._root.mkdir(parents=True, exist_ok=True)  # 确保目录存在





    async def save_job(self, job: FinetuneJob) -> None:

        data = {  # 手动序列化

            "id": job.id,

            "dataset_id": job.dataset_id,

            "base_model": job.base_model,

            "lora_rank": job.lora_rank,

            "status": job.status.value,

            "metrics": job.metrics,

            "ab_compare": job.ab_compare,

            "created_at": job.created_at,

            "completed_at": job.completed_at,

        }

        (self._root / f"{job.id}.json").write_text(  # 写入 JSON

            json.dumps(data, ensure_ascii=False, indent=2),

            encoding="utf-8",

        )





    async def get_job(self, job_id: str) -> FinetuneJob | None:

        path = self._root / f"{job_id}.json"  # 任务文件

        if not path.exists():

            return None  # 不存在

        data = json.loads(path.read_text(encoding="utf-8"))  # 读取 JSON

        return FinetuneJob(  # 重建实体

            id=data["id"],

            dataset_id=data["dataset_id"],

            base_model=data["base_model"],

            lora_rank=data["lora_rank"],

            status=JobStatus(data.get("status", "pending")),

            metrics=data.get("metrics", {}),

            ab_compare=data.get("ab_compare"),

            created_at=data.get("created_at", ""),

            completed_at=data.get("completed_at"),

        )
