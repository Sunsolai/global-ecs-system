"""SDD 效能提升上下文 - 应用用例."""





import uuid  # 导入 UUID 生成



from app.contexts.sdd.domain.run import RunStatus, SddRun  # 导入领域实体

from app.contexts.sdd.domain.ports import PipelineRunnerPort, SddRunRepository  # 导入端口





# 启动 SDD 流水线用例

class StartRunUseCase:

    """接收规格文本并执行 spec -> plan -> code -> test -> review 流水线."""





    def __init__(self, repo: SddRunRepository, runner: PipelineRunnerPort) -> None:

        self._repo = repo  # 注入仓储

        self._runner = runner  # 注入流水线执行器





    async def execute(self, spec_text: str, tenant_id: str = "default", defer: bool = False) -> SddRun:

        run = SddRun(id=str(uuid.uuid4()), spec_text=spec_text, tenant_id=tenant_id)  # 构造运行

        if defer:  # 异步路径只保存待执行运行

            run.status = RunStatus.PENDING

            await self._repo.save(run)

            return run

        run.status = RunStatus.RUNNING  # 标记运行中

        run = await self._runner.execute(run)  # 执行流水线

        await self._repo.save(run)  # 持久化

        return run  # 返回实体



    async def resume(self, run_id: str, tenant_id: str) -> SddRun:

        run = await self._repo.get_by_id(run_id, tenant_id=tenant_id)  # 加载运行

        if run is None:

            raise ValueError(f"运行不存在: {run_id}")

        if run.status == RunStatus.COMPLETED:  # 已完成不重复执行

            return run

        if run.status == RunStatus.FAILED:  # 失败重试前清空阶段，避免重复追加

            run.stage_results.clear()

        run.status = RunStatus.RUNNING  # 标记运行中

        run = await self._runner.execute(run)  # 执行流水线

        await self._repo.save(run)  # 持久化

        return run





# 查询 SDD 运行用例

class GetRunUseCase:

    """查询流水线运行详情与各阶段产出."""





    def __init__(self, repo: SddRunRepository) -> None:

        self._repo = repo  # 注入仓储





    async def execute(self, run_id: str, tenant_id: str | None = None) -> SddRun:

        run = await self._repo.get_by_id(run_id, tenant_id=tenant_id)  # 加载运行

        if run is None:

            raise ValueError(f"运行不存在: {run_id}")

        return run  # 返回实体
