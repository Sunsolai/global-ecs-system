"""Worker 一次消费：事件增量与 pending 扫描."""



from collections.abc import Awaitable, Callable  # 导入可调用类型



from app.config import settings  # 导入配置

from app.infra.jobs.service import PlatformJob, PlatformJobService  # 导入任务服务





# 长任务主题

TOPICS = (

    "dataplatform.pipeline",

    "dataplatform.synthesize",

    "knowledge.vectorize",

    "videoclip.analyze",

    "videoclip.clip",

    "finetune.job",

    "sdd.run",

)





# 处理函数：接收容器与任务，返回可写入 result 的字典

Handler = Callable[[object, PlatformJob], Awaitable[dict]]





async def _handle_pipeline(container, job: PlatformJob) -> dict:

    from app.infra.context import RequestContext  # 延迟导入



    ctx = RequestContext(tenant_id=job.tenant_id, user_id="worker")  # Worker 身份

    return await container.bundle.dp_pipeline.run_pipeline(ctx)  # 执行管道





async def _handle_synthesize(container, job: PlatformJob) -> dict:

    from app.infra.context import RequestContext  # 延迟导入



    ctx = RequestContext(tenant_id=job.tenant_id, user_id="worker")  # Worker 身份

    payload = job.payload or {}  # 入队参数

    return await container.bundle.dp_synthesize.execute(

        ctx,

        count=int(payload.get("count", 100)),

        record_type=str(payload.get("record_type", "dialogue")),

    )  # 合成数据





async def _handle_vectorize(container, job: PlatformJob) -> dict:

    from app.contexts.knowledge.application.usecases import VectorizeAssetUseCase  # 延迟导入



    asset = await VectorizeAssetUseCase(container.bundle.knowledge).execute(

        job.payload["asset_id"],

        tenant_id=job.tenant_id,

    )  # 向量化

    return {"id": asset.id, "review_status": asset.review_status.value, "vector_id": asset.vector_id}





async def _handle_analyze(container, job: PlatformJob) -> dict:

    from app.contexts.videoclip.application.usecases import CreateProjectUseCase  # 延迟导入

    from app.contexts.videoclip.infrastructure.asr_analyzer import build_transcript_analyzer  # 延迟导入



    analyzer = build_transcript_analyzer(container.llm, container.metrics)  # mock/live

    usecase = CreateProjectUseCase(container.bundle.videoclip, analyzer)  # 用例

    project = await usecase.analyze(job.payload["project_id"], tenant_id=job.tenant_id)  # 分析

    return {

        "project_id": project.id,

        "status": project.status.value,

        "transcript_segments": len(project.transcript),

        "highlights": len(project.highlights),

    }





async def _handle_clip(container, job: PlatformJob) -> dict:

    from app.contexts.videoclip.application.usecases import GenerateClipUseCase  # 延迟导入

    from app.contexts.videoclip.infrastructure.ffmpeg_runner import FfmpegRunner  # 延迟导入



    usecase = GenerateClipUseCase(container.bundle.videoclip, FfmpegRunner())  # 用例

    result = await usecase.execute(

        job.payload["project_id"],

        job.payload.get("platform", "douyin"),

        tenant_id=job.tenant_id,

    )  # 切片

    return result





async def _handle_finetune(container, job: PlatformJob) -> dict:

    from app.config import settings as app_settings  # 延迟导入

    from app.contexts.finetune.application.usecases import SubmitJobUseCase  # 延迟导入

    from app.contexts.finetune.infrastructure.mock_trainer import MockLoRATrainer  # 延迟导入

    from app.infra.harness.eval_gate import apply_finetune_eval_gate  # 延迟导入



    usecase = SubmitJobUseCase(

        container.bundle.finetune_jobs,

        container.bundle.finetune_datasets,

        MockLoRATrainer(),

    )  # 用例

    trained = await usecase.run_pending(job.payload["job_id"], job.tenant_id)  # 训练

    if app_settings.eval_gate_enabled:  # 与同步路径相同的门禁

        trained = await apply_finetune_eval_gate(container, trained)

        await container.bundle.finetune_jobs.save_job(trained)

    return {"job_id": trained.id, "status": trained.status.value, "metrics": trained.metrics, "ab_compare": trained.ab_compare}





async def _handle_sdd(container, job: PlatformJob) -> dict:

    from app.contexts.sdd.application.usecases import StartRunUseCase  # 延迟导入

    from app.contexts.sdd.infrastructure.factory import build_pipeline_runner  # 延迟导入



    runner = build_pipeline_runner(container.llm, container.metrics)  # mock/live

    usecase = StartRunUseCase(container.bundle.sdd, runner)  # 用例

    run = await usecase.resume(job.payload["run_id"], job.tenant_id)  # 继续执行

    return {"run_id": run.id, "status": run.status.value, "stages_completed": len(run.stage_results)}





HANDLERS: dict[str, Handler] = {

    "dataplatform.pipeline": _handle_pipeline,

    "dataplatform.synthesize": _handle_synthesize,

    "knowledge.vectorize": _handle_vectorize,

    "videoclip.analyze": _handle_analyze,

    "videoclip.clip": _handle_clip,

    "finetune.job": _handle_finetune,

    "sdd.run": _handle_sdd,

}





# 领取并执行单个任务。已完成或执行中返回 skipped

async def process_job(

    jobs: PlatformJobService,

    tenant_id: str,

    job_id: str,

    handler: Callable[[PlatformJob], Awaitable[dict]],

    max_attempts: int | None = None,

) -> str:

    claimed = await jobs.claim(tenant_id, job_id)  # 仅 pending 可领取

    if claimed is None:  # 已完成、失败或执行中

        return "skipped"

    try:

        result = await handler(claimed)  # 执行

        await jobs.complete(tenant_id, job_id, result if isinstance(result, dict) else {"ok": True})  # 成功

        return "completed"

    except Exception as exc:  # 失败后按次数决定是否回到 pending

        await jobs.fail(tenant_id, job_id, str(exc), max_attempts or settings.worker_max_attempts)

        return "failed"





# 消费一轮：先读事件，再捡漏 pending。本轮已处理的任务不立即重试

async def drain_once(container, handlers: dict[str, Handler] | None = None) -> int:

    active = handlers or HANDLERS  # 允许测试替换处理函数

    jobs: PlatformJobService = container.bundle.jobs  # 任务服务

    bus = container.event_bus  # 事件总线

    processed = 0  # 实际执行次数，跳过不计数

    seen: set[tuple[str, str]] = set()  # 本轮已见任务



    for topic in TOPICS:  # 按主题增量读取

        last = await jobs.offset(topic)  # 游标

        messages = await bus.read(topic, last_id=last or None, count=50)  # 新消息

        new_last = last  # 准备推进游标

        for message in messages:

            payload = message.payload or {}  # 消息体

            job_id = payload.get("job_id")  # 任务 ID

            tenant_id = payload.get("tenant_id", "default")  # 租户

            if job_id:

                seen.add((tenant_id, job_id))  # 本轮不再从 pending 重试

                outcome = await _dispatch(container, jobs, tenant_id, job_id, active)  # 分发

                if outcome != "skipped":

                    processed += 1

            new_last = message.message_id  # 推进到本条

        if new_last and new_last != last:  # 有新游标

            await jobs.save_offset(topic, new_last)



    for pending in await jobs.list_pending():  # 捡漏未唤醒的任务

        key = (pending.tenant_id, pending.id)

        if key in seen:  # 本轮事件已处理过

            continue

        seen.add(key)

        outcome = await _dispatch(container, jobs, pending.tenant_id, pending.id, active)

        if outcome != "skipped":

            processed += 1

    return processed





async def _dispatch(container, jobs: PlatformJobService, tenant_id: str, job_id: str, handlers: dict[str, Handler]) -> str:

    current = await jobs.get(tenant_id, job_id)  # 读取主题

    if current is None:  # 消息指向不存在的任务

        return "skipped"

    handler = handlers.get(current.topic)  # 主题处理函数

    if handler is None:  # 未知主题直接失败

        await jobs.claim(tenant_id, job_id)  # 计入一次尝试，避免永久 pending

        await jobs.fail(tenant_id, job_id, f"unknown topic {current.topic}", 1)

        return "failed"



    async def _run(job: PlatformJob) -> dict:

        return await handler(container, job)  # 适配 process_job 的单参数签名



    return await process_job(jobs, tenant_id, job_id, _run)  # 领取并执行
