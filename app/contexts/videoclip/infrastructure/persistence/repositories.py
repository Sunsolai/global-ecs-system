"""视频切片上下文 - SQL 仓储."""



from dataclasses import asdict  # 导入 dataclass 转字典

from sqlalchemy import select  # 导入查询



from app.contexts.videoclip.domain.project import (  # 导入实体

    ClipResult,

    Highlight,

    PlatformSpec,

    ProjectStatus,

    TranscriptSegment,

    VideoProject,

)

from app.contexts.videoclip.infrastructure.persistence.models import VideoProjectModel  # 导入 ORM

from app.infra.persistence.engine import Database  # 导入数据库门面

from app.infra.persistence.uow import transactional_session  # 导入事务会话





# 视频项目仓储

class SqlVideoProjectRepository:

    """按租户保存视频项目元数据."""



    def __init__(self, db: Database) -> None:

        self._db = db  # 数据库门面



    async def save(self, project: VideoProject) -> None:

        clips = [

            {

                "clip_id": clip.clip_id,

                "output_path": clip.output_path,

                "platform": clip.platform.value,

                "duration_sec": clip.duration_sec,

                "mode": clip.mode,

            }

            for clip in project.clips

        ]

        async with transactional_session(self._db) as session:  # 事务会话

            await session.merge(VideoProjectModel(

                tenant_id=project.tenant_id,

                id=project.id,

                source_uri=project.source_uri,

                title=project.title,

                status=project.status.value,

                transcript=[asdict(item) for item in project.transcript],

                highlights=[asdict(item) for item in project.highlights],

                clips=clips,

            ))  # upsert



    async def get_by_id(self, project_id: str, tenant_id: str | None = None) -> VideoProject | None:

        if not tenant_id:

            return None

        async with transactional_session(self._db) as session:  # 事务会话

            row = await session.get(VideoProjectModel, {"tenant_id": tenant_id, "id": project_id})  # 主键

        return self._to_entity(row) if row else None



    async def list_projects(self, tenant_id: str) -> list[VideoProject]:

        async with transactional_session(self._db) as session:  # 事务会话

            rows = (await session.execute(

                select(VideoProjectModel).where(VideoProjectModel.tenant_id == tenant_id)

            )).scalars().all()  # 本租户项目

        return [self._to_entity(row) for row in rows]



    def _to_entity(self, row: VideoProjectModel) -> VideoProject:

        project = VideoProject(

            id=row.id,

            source_uri=row.source_uri,

            title=row.title,

            status=ProjectStatus(row.status),

            transcript=[TranscriptSegment(**item) for item in (row.transcript or [])],

            highlights=[Highlight(**item) for item in (row.highlights or [])],

            tenant_id=row.tenant_id,

        )

        for item in row.clips or []:  # 重建切片

            project.clips.append(ClipResult(

                clip_id=item["clip_id"],

                output_path=item["output_path"],

                platform=PlatformSpec(item["platform"]),

                duration_sec=item["duration_sec"],

                mode=item["mode"],

            ))

        return project
