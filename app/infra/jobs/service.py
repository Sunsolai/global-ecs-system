"""平台任务仓储：入队、领取、完成与游标."""



import uuid  # 导入 UUID

from dataclasses import dataclass  # 导入数据类



from sqlalchemy import select  # 导入查询



from app.infra.jobs.models import PlatformJobModel, WorkerOffsetModel  # 导入 ORM

from app.infra.persistence.engine import Database  # 导入数据库门面

from app.infra.persistence.uow import transactional_session  # 导入事务会话





# 任务视图，脱离 ORM 会话传递

@dataclass

class PlatformJob:

    id: str  # 任务 ID

    tenant_id: str  # 租户

    topic: str  # 主题

    status: str  # 状态

    payload: dict  # 参数

    result: dict | None  # 结果

    error: str  # 错误

    attempts: int  # 尝试次数

    resource_id: str  # 关联聚合





def _view(row: PlatformJobModel) -> PlatformJob:

    return PlatformJob(

        id=row.id,

        tenant_id=row.tenant_id,

        topic=row.topic,

        status=row.status,

        payload=dict(row.payload or {}),

        result=dict(row.result) if row.result else None,

        error=row.error or "",

        attempts=int(row.attempts or 0),

        resource_id=row.resource_id or "",

    )





# 平台任务服务

class PlatformJobService:

    """SQL 中的任务事实来源。事件总线只负责唤醒."""



    def __init__(self, db: Database) -> None:

        self._db = db  # 数据库门面



    async def enqueue(self, *, tenant_id: str, topic: str, payload: dict, resource_id: str, event_bus) -> PlatformJob:

        job_id = uuid.uuid4().hex  # 新任务 ID

        async with transactional_session(self._db) as session:  # 先落库

            row = PlatformJobModel(

                tenant_id=tenant_id,

                id=job_id,

                topic=topic,

                status="pending",

                payload=dict(payload or {}),

                result=None,

                error="",

                attempts=0,

                resource_id=resource_id,

            )

            session.add(row)  # 插入

            await session.flush()  # 取得默认值

            view = _view(row)  # 拷贝视图

        await event_bus.publish(topic, {"job_id": job_id, "tenant_id": tenant_id})  # 唤醒 Worker

        return view



    async def get(self, tenant_id: str, job_id: str) -> PlatformJob | None:

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(PlatformJobModel, {"tenant_id": tenant_id, "id": job_id})  # 主键

            return _view(row) if row else None



    async def list_pending(self, limit: int = 50) -> list[PlatformJob]:

        async with transactional_session(self._db) as session:  # 事务会话

            rows = (await session.execute(

                select(PlatformJobModel).where(PlatformJobModel.status == "pending").limit(limit)

            )).scalars().all()  # 跨租户扫描待执行任务

            return [_view(row) for row in rows]



    async def claim(self, tenant_id: str, job_id: str) -> PlatformJob | None:

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(PlatformJobModel, {"tenant_id": tenant_id, "id": job_id})  # 主键

            if row is None or row.status != "pending":  # 只有 pending 可领取

                return None

            row.attempts = int(row.attempts or 0) + 1  # 计入一次尝试

            row.status = "running"  # 标记执行中

            row.error = ""  # 清空旧错误

            await session.flush()  # 写回

            return _view(row)



    async def complete(self, tenant_id: str, job_id: str, result: dict) -> None:

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(PlatformJobModel, {"tenant_id": tenant_id, "id": job_id})  # 主键

            if row is None or row.status == "completed":  # 已完成则保持

                return

            row.status = "completed"  # 完成

            row.result = dict(result or {})  # 结果

            row.error = ""  # 清空错误



    async def fail(self, tenant_id: str, job_id: str, error: str, max_attempts: int) -> None:

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(PlatformJobModel, {"tenant_id": tenant_id, "id": job_id})  # 主键

            if row is None:  # 不存在

                return

            row.error = (error or "")[:2000]  # 截断错误

            if int(row.attempts or 0) >= max_attempts:  # 达到上限

                row.status = "failed"

            else:

                row.status = "pending"  # 回到队列等待下次消费



    async def offset(self, topic: str) -> str:

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(WorkerOffsetModel, topic)  # 主题游标

            return row.last_id if row else ""



    async def save_offset(self, topic: str, last_id: str) -> None:

        async with transactional_session(self._db) as session:  # 事务会话

            await session.merge(WorkerOffsetModel(topic=topic, last_id=last_id))  # upsert 游标
