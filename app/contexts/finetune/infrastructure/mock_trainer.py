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

        sample_records = list(
            finetune_samples()
            or [
                {"instruction": "解释关税", "output": "关税按商品类别和目的地计算"},
            ]
        )

        sample_records.extend(self._merge_reward_records(fmt))
        sample_records.extend(self._merge_reflection_records())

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

    @staticmethod
    def _merge_reward_records(fmt: DatasetFormat) -> list[dict]:
        """把最新评测 reward JSONL 并入训练集；DPO 尝试构造 chosen/rejected."""
        try:
            from app.infra.harness.reward_store import RewardStore
        except Exception:
            return []

        records = RewardStore().load_records()
        if not records:
            return []

        if fmt == DatasetFormat.DPO:
            by_query: dict[str, list[dict]] = {}
            for item in records:
                query = str(item.get("query") or "").strip()
                if not query or item.get("reward_score") is None:
                    continue
                by_query.setdefault(query, []).append(item)
            pairs: list[dict] = []
            for query, items in by_query.items():
                ranked = sorted(items, key=lambda x: float(x.get("reward_score") or 0), reverse=True)
                if len(ranked) < 2:
                    continue
                chosen = ranked[0]
                rejected = ranked[-1]
                if float(chosen.get("reward_score") or 0) <= float(rejected.get("reward_score") or 0):
                    continue
                pairs.append(
                    {
                        "prompt": query,
                        "chosen": chosen.get("response") or "",
                        "rejected": rejected.get("response") or "",
                        "reward_chosen": chosen.get("reward_score"),
                        "reward_rejected": rejected.get("reward_score"),
                        "source": "eval_reward",
                    }
                )
            return pairs

        merged: list[dict] = []
        for item in records:
            query = str(item.get("query") or "").strip()
            response = str(item.get("response") or "").strip()
            if not query or not response:
                continue
            merged.append(
                {
                    "instruction": query,
                    "output": response,
                    "reward_score": item.get("reward_score"),
                    "source": "eval_reward",
                }
            )
        return merged

    @staticmethod
    def _merge_reflection_records() -> list[dict]:
        """把最新失败反思并入 SFT 样本."""
        try:
            from app.config import settings
            from pathlib import Path
            import json as _json
        except Exception:
            return []

        root = Path(settings.eval_reflection_dir)
        if not root.is_dir():
            return []
        files = sorted(root.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
        if not files:
            return []
        merged: list[dict] = []
        for line in files[0].read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            item = _json.loads(line)
            query = str(item.get("query") or "").strip()
            reflection = str(item.get("reflection") or "").strip()
            if not query or not reflection:
                continue
            merged.append(
                {
                    "instruction": f"{query}\n\n[评测反思]\n{reflection}",
                    "output": item.get("answer_preview") or reflection,
                    "source": "eval_reflection",
                }
            )
        return merged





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

        ab_compare = {  # 占位，Harness 门禁会覆盖为真实指标

            "gate_passed": None,

            "pending_harness_gate": True,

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

        data = asdict(dataset)  # 转字典，含 tenant_id

        data["format"] = dataset.format.value  # 枚举转字符串

        (self._root / f"{dataset.id}_meta.json").write_text(  # 写入元数据

            json.dumps(data, ensure_ascii=False, indent=2),

            encoding="utf-8",

        )





    async def get_dataset(self, dataset_id: str, tenant_id: str | None = None) -> FinetuneDataset | None:

        path = self._root / f"{dataset_id}_meta.json"  # 元数据文件

        if not path.exists():

            return None  # 不存在

        data = json.loads(path.read_text(encoding="utf-8"))  # 读取 JSON

        dataset = FinetuneDataset(  # 重建实体

            id=data["id"],

            name=data["name"],

            format=DatasetFormat(data["format"]),

            record_count=data["record_count"],

            source_query=data["source_query"],

            file_path=data["file_path"],

            tenant_id=data.get("tenant_id", "default"),

            created_at=data.get("created_at", ""),

        )

        if tenant_id is not None and dataset.tenant_id != tenant_id:  # 租户不匹配

            return None

        return dataset



    async def list_datasets(self, tenant_id: str) -> list[FinetuneDataset]:

        datasets: list[FinetuneDataset] = []  # 结果

        for path in sorted(self._root.glob("*_meta.json")):  # 元数据文件

            dataset = await self.get_dataset(path.name.replace("_meta.json", ""))  # 不按租户预过滤

            if dataset and dataset.tenant_id == tenant_id:  # 再按租户收录

                datasets.append(dataset)

        return datasets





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

            "tenant_id": job.tenant_id,

        }

        (self._root / f"{job.id}.json").write_text(  # 写入 JSON

            json.dumps(data, ensure_ascii=False, indent=2),

            encoding="utf-8",

        )





    async def get_job(self, job_id: str, tenant_id: str | None = None) -> FinetuneJob | None:

        path = self._root / f"{job_id}.json"  # 任务文件

        if not path.exists():

            return None  # 不存在

        data = json.loads(path.read_text(encoding="utf-8"))  # 读取 JSON

        job = FinetuneJob(  # 重建实体

            id=data["id"],

            dataset_id=data["dataset_id"],

            base_model=data["base_model"],

            lora_rank=data["lora_rank"],

            status=JobStatus(data.get("status", "pending")),

            metrics=data.get("metrics", {}),

            ab_compare=data.get("ab_compare"),

            tenant_id=data.get("tenant_id", "default"),

            created_at=data.get("created_at", ""),

            completed_at=data.get("completed_at"),

        )

        if tenant_id is not None and job.tenant_id != tenant_id:  # 租户不匹配

            return None

        return job



    async def list_jobs(self, tenant_id: str) -> list[FinetuneJob]:

        jobs: list[FinetuneJob] = []  # 结果

        for path in sorted(self._root.glob("*.json")):  # 任务文件

            job = await self.get_job(path.stem)  # 读取

            if job and job.tenant_id == tenant_id:  # 仅本租户

                jobs.append(job)

        return jobs
