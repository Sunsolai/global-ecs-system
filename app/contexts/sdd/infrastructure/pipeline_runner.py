"""SDD 效能提升上下文 - Mock 流水线执行器与 JSON 仓储."""





import json  # 导入 JSON 序列化

import time  # 导入计时

from pathlib import Path  # 导入路径处理



from app.contexts.sdd.domain.run import (  # 导入领域实体

    PipelineStage,

    RunStatus,

    SddRun,

    STAGE_ORDER,

    StageResult,

)





DEFAULT_STORE = Path("data/sdd_runs")  # SDD 运行 JSON 存储





# Mock 流水线执行器

class MockPipelineRunner:

    """内联 Mock：依次执行 spec -> plan -> code -> test -> review."""



    mode = "mock"





    async def execute(self, run: SddRun) -> SddRun:

        for stage in STAGE_ORDER:  # 按序执行各阶段

            started = time.monotonic()  # 阶段起始时间

            output = self._mock_stage_output(stage, run.spec_text)  # 模拟阶段产出

            elapsed_ms = int((time.monotonic() - started) * 1000)  # 耗时毫秒

            result = StageResult(stage=stage, status="success", output=output, duration_ms=elapsed_ms)  # 构造结果

            run.add_stage_result(result)  # 追加到运行

        run.mark_completed()  # 标记完成

        return run  # 返回更新后运行





    # 各阶段 Mock 产出

    def _mock_stage_output(self, stage: PipelineStage, spec_text: str) -> dict:

        if stage == PipelineStage.SPEC:

            return {"parsed_requirements": spec_text.split("\n")[:5], "complexity": "medium"}  # 规格解析

        if stage == PipelineStage.PLAN:

            return {"tasks": ["设计 API", "实现领域层", "编写测试"], "estimate_hours": 8}  # 计划

        if stage == PipelineStage.CODE:

            return {"files_generated": 3, "lines_of_code": 120}  # 代码生成

        if stage == PipelineStage.TEST:

            return {"tests_run": 5, "passed": 5, "failed": 0}  # 测试

        if stage == PipelineStage.REVIEW:

            return {"issues_found": 1, "severity": "low", "approved": True}  # 评审

        return {}  # 默认空产出





# 运行实体转字典

def _run_to_dict(run: SddRun) -> dict:

    return {  # 手动序列化

        "id": run.id,

        "spec_text": run.spec_text,

        "status": run.status.value,

        "current_stage": run.current_stage.value if run.current_stage else None,

        "stage_results": [

            {

                "stage": sr.stage.value,

                "status": sr.status,

                "output": sr.output,

                "duration_ms": sr.duration_ms,

            }

            for sr in run.stage_results

        ],

        "created_at": run.created_at,

        "completed_at": run.completed_at,

        "tenant_id": run.tenant_id,

    }





# 字典转运行实体

def _run_from_dict(data: dict) -> SddRun:

    run = SddRun(  # 重建运行

        id=data["id"],

        spec_text=data["spec_text"],

        status=RunStatus(data.get("status", "pending")),

        created_at=data.get("created_at", ""),

        completed_at=data.get("completed_at"),

        tenant_id=data.get("tenant_id", "default"),

    )

    if data.get("current_stage"):  # 重建当前阶段

        run.current_stage = PipelineStage(data["current_stage"])

    for sr in data.get("stage_results", []):  # 重建阶段结果

        run.stage_results.append(StageResult(

            stage=PipelineStage(sr["stage"]),

            status=sr["status"],

            output=sr.get("output", {}),

            duration_ms=sr.get("duration_ms", 0),

        ))

    return run  # 返回实体





# JSON 文件 SDD 运行仓储

class JsonSddRunRepository:

    """将 SDD 运行持久化到 data/sdd_runs/."""





    def __init__(self, root: Path | None = None) -> None:

        self._root = root or DEFAULT_STORE  # 存储根目录

        self._root.mkdir(parents=True, exist_ok=True)  # 确保目录存在





    async def save(self, run: SddRun) -> None:

        (self._root / f"{run.id}.json").write_text(  # 写入 JSON

            json.dumps(_run_to_dict(run), ensure_ascii=False, indent=2),

            encoding="utf-8",

        )





    async def get_by_id(self, run_id: str, tenant_id: str | None = None) -> SddRun | None:

        path = self._root / f"{run_id}.json"  # 目标文件

        if not path.exists():

            return None  # 不存在

        run = _run_from_dict(json.loads(path.read_text(encoding="utf-8")))  # 反序列化

        if tenant_id is not None and run.tenant_id != tenant_id:  # 租户不匹配

            return None

        return run



    async def list_runs(self, tenant_id: str) -> list[SddRun]:

        runs: list[SddRun] = []  # 结果

        for path in sorted(self._root.glob("*.json")):  # 遍历运行文件

            run = _run_from_dict(json.loads(path.read_text(encoding="utf-8")))  # 反序列化

            if run.tenant_id == tenant_id:  # 仅本租户

                runs.append(run)

        return runs
