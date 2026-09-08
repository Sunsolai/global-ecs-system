"""视频切片上下文 - 表现层路由."""





from fastapi import APIRouter, Depends, HTTPException  # 导入路由与异常

from pydantic import BaseModel, Field  # 导入请求模型



from app.composition import Container, get_container  # 导入依赖容器

from app.config import settings  # 导入配置

from app.contexts.videoclip.application.usecases import CreateProjectUseCase, GenerateClipUseCase  # 导入用例

from app.contexts.videoclip.infrastructure.asr_analyzer import build_transcript_analyzer  # 导入 ASR 工厂

from app.contexts.videoclip.infrastructure.ffmpeg_runner import FfmpegRunner  # 导入 FFmpeg 执行器

from app.contexts.videoclip.infrastructure.file_store import JsonProjectRepository  # 导入仓储





router = APIRouter(prefix="/videoclip", tags=["videoclip"])  # 视频切片路由器

_repo = JsonProjectRepository()  # 项目仓储

_runner = FfmpegRunner()  # FFmpeg 双模执行器





# 创建项目请求体

class CreateProjectRequest(BaseModel):

    title: str  # 项目标题

    source_uri: str  # 源视频 URI





# 生成切片请求体

class ClipRequest(BaseModel):

    platform: str = Field(default="douyin", description="douyin | xiaohongshu | youtube_shorts")  # 目标平台





# 创建视频切片项目

@router.post("/projects")

async def create_project(req: CreateProjectRequest, container: Container = Depends(get_container)):

    analyzer = build_transcript_analyzer(container.llm, container.metrics)

    usecase = CreateProjectUseCase(_repo, analyzer)

    project = await usecase.execute(title=req.title, source_uri=req.source_uri)

    return {

        "project_id": project.id,

        "title": project.title,

        "status": project.status.value,

        "analysis_mode": getattr(analyzer, "mode", settings.resolved_asr_mode()),

        "transcript_segments": len(project.transcript),

        "highlights": [

            {"start_sec": h.start_sec, "end_sec": h.end_sec, "score": h.score, "reason": h.reason}

            for h in project.highlights

        ],

    }





# 生成平台适配切片

@router.post("/projects/{project_id}/clip")

async def generate_clip(project_id: str, req: ClipRequest):

    usecase = GenerateClipUseCase(_repo, _runner)

    try:

        result = await usecase.execute(project_id, req.platform)

        if isinstance(result, dict):

            result.setdefault("ffmpeg_mode", settings.resolved_ffmpeg_mode())

        return result

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc
