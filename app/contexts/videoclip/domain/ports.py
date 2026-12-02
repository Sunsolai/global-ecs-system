"""视频切片上下文 - 领域出站端口."""





from typing import Protocol, runtime_checkable  # 导入协议类型与运行时检查装饰器



from app.contexts.videoclip.domain.project import ClipResult, Highlight, TranscriptSegment, VideoProject  # 导入实体





# 视频项目仓储端口

@runtime_checkable

class VideoProjectRepository(Protocol):

    """视频切片项目持久化端口."""





    async def save(self, project: VideoProject) -> None: ...





    async def get_by_id(self, project_id: str, tenant_id: str | None = None) -> VideoProject | None: ...



    async def list_projects(self, tenant_id: str) -> list[VideoProject]: ...





# FFmpeg 切片执行端口

@runtime_checkable

class ClipRunnerPort(Protocol):

    """视频切片执行端口：live ffmpeg 或 mock."""





    async def generate_clip(

        self,

        *,

        source_uri: str,

        start_sec: float,

        end_sec: float,

        platform: str,

        output_dir: str,

    ) -> ClipResult: ...





# 转写与亮点检测端口

@runtime_checkable

class TranscriptAnalyzerPort(Protocol):

    """转写与亮点检测端口."""





    async def analyze(self, source_uri: str) -> tuple[list[TranscriptSegment], list[Highlight]]: ...
