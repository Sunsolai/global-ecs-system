"""SDD 效能提升上下文 - 领域出站端口."""





from typing import Protocol, runtime_checkable  # 导入协议类型与运行时检查装饰器



from app.contexts.sdd.domain.run import SddRun, StageResult  # 导入领域实体





# SDD 运行仓储端口

@runtime_checkable

class SddRunRepository(Protocol):

    """SDD 流水线运行持久化端口."""





    async def save(self, run: SddRun) -> None: ...





    async def get_by_id(self, run_id: str, tenant_id: str | None = None) -> SddRun | None: ...



    async def list_runs(self, tenant_id: str) -> list[SddRun]: ...





# 流水线执行端口

@runtime_checkable

class PipelineRunnerPort(Protocol):

    """规格驱动流水线执行端口."""





    async def execute(self, run: SddRun) -> SddRun: ...
