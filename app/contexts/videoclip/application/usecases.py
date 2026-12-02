"""视频切片上下文 - 应用用例."""





import uuid  # 导入 UUID 生成



from app.contexts.videoclip.domain.project import VideoProject  # 导入领域实体

from app.contexts.videoclip.domain.ports import (  # 导入端口

    ClipRunnerPort,

    TranscriptAnalyzerPort,

    VideoProjectRepository,

)





# 创建视频项目用例

class CreateProjectUseCase:

    """创建视频切片项目并执行转写与亮点检测."""





    def __init__(

        self,

        repo: VideoProjectRepository,

        analyzer: TranscriptAnalyzerPort,

    ) -> None:

        self._repo = repo  # 注入仓储

        self._analyzer = analyzer  # 注入分析器





    async def execute(self, *, title: str, source_uri: str, tenant_id: str = "default", defer: bool = False) -> VideoProject:

        project = VideoProject(  # 构造项目

            id=str(uuid.uuid4()),

            source_uri=source_uri,

            title=title,

            tenant_id=tenant_id,

        )

        if defer:  # 异步路径只落库，转写交给 Worker

            await self._repo.save(project)

            return project

        transcript, highlights = await self._analyzer.analyze(source_uri)  # 转写与亮点

        project.set_transcript_and_highlights(transcript, highlights)  # 绑定结果

        await self._repo.save(project)  # 持久化

        return project  # 返回实体



    async def analyze(self, project_id: str, tenant_id: str = "default") -> VideoProject:

        project = await self._repo.get_by_id(project_id, tenant_id=tenant_id)  # 加载项目

        if project is None:

            raise ValueError(f"项目不存在: {project_id}")

        transcript, highlights = await self._analyzer.analyze(project.source_uri)  # 转写与亮点

        project.set_transcript_and_highlights(transcript, highlights)  # 已有转写时领域方法会短路

        await self._repo.save(project)  # 持久化

        return project





# 生成切片用例

class GenerateClipUseCase:

    """基于亮点生成平台适配切片."""





    def __init__(

        self,

        repo: VideoProjectRepository,

        runner: ClipRunnerPort,

    ) -> None:

        self._repo = repo  # 注入仓储

        self._runner = runner  # 注入切片执行器





    async def execute(self, project_id: str, platform: str, tenant_id: str = "default") -> dict:

        project = await self._repo.get_by_id(project_id, tenant_id=tenant_id)  # 加载项目

        if project is None:

            raise ValueError(f"项目不存在: {project_id}")

        if not project.highlights:

            raise ValueError("项目尚无亮点，请先创建项目")

        best = max(project.highlights, key=lambda h: h.score)  # 取得分最高亮点

        clip = await self._runner.generate_clip(  # 执行切片

            source_uri=project.source_uri,

            start_sec=best.start_sec,

            end_sec=best.end_sec,

            platform=platform,

            output_dir=f"data/videoclip/{project_id}",

        )

        project.add_clip(clip)  # 绑定切片

        await self._repo.save(project)  # 持久化

        return {  # 返回切片摘要

            "clip_id": clip.clip_id,

            "output_path": clip.output_path,

            "platform": clip.platform.value,

            "duration_sec": clip.duration_sec,

            "mode": clip.mode,

            "highlight_reason": best.reason,

        }
