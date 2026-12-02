"""视频切片上下文 - 表现层路由."""



from fastapi import APIRouter, Depends, HTTPException  # 导入路由与异常

from fastapi.responses import JSONResponse  # 导入 JSON 响应

from pydantic import BaseModel, Field  # 导入请求模型



from app.composition import Container, get_container  # 导入依赖容器

from app.config import settings  # 导入配置

from app.contexts.videoclip.application.usecases import CreateProjectUseCase, GenerateClipUseCase  # 导入用例

from app.contexts.videoclip.infrastructure.asr_analyzer import build_transcript_analyzer  # 导入 ASR 工厂

from app.contexts.videoclip.infrastructure.ffmpeg_runner import FfmpegRunner  # 导入 FFmpeg 执行器

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.dependencies import get_auth_context  # 导入鉴权





router = APIRouter(prefix="/videoclip", tags=["videoclip"])  # 视频切片路由器





# 创建项目请求体

class CreateProjectRequest(BaseModel):

    title: str  # 项目标题

    source_uri: str  # 源视频 URI

    async_run: bool = False  # 为真时只创建项目并入队分析





# 生成切片请求体

class ClipRequest(BaseModel):

    platform: str = Field(default="douyin", description="douyin | xiaohongshu | youtube_shorts")  # 目标平台

    async_run: bool = False  # 为真时只入队





def _project_summary(project) -> dict:

    return {

        "project_id": project.id,

        "title": project.title,

        "status": project.status.value,

        "source_uri": project.source_uri,

        "transcript_segments": len(project.transcript),

        "highlights": [

            {"start_sec": item.start_sec, "end_sec": item.end_sec, "score": item.score, "reason": item.reason}

            for item in project.highlights

        ],

        "clips": [

            {

                "clip_id": clip.clip_id,

                "output_path": clip.output_path,

                "platform": clip.platform.value,

                "duration_sec": clip.duration_sec,

                "mode": clip.mode,

            }

            for clip in project.clips

        ],

    }





# 创建视频切片项目

@router.post("/projects")

async def create_project(

    req: CreateProjectRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    analyzer = build_transcript_analyzer(container.llm, container.metrics)  # mock/live

    usecase = CreateProjectUseCase(container.bundle.videoclip, analyzer)  # 用例

    if req.async_run:  # 先落 created 项目，再入队分析

        project = await usecase.execute(

            title=req.title,

            source_uri=req.source_uri,

            tenant_id=auth_ctx.tenant_id,

            defer=True,

        )

        job = await container.bundle.jobs.enqueue(

            tenant_id=auth_ctx.tenant_id,

            topic="videoclip.analyze",

            payload={"project_id": project.id},

            resource_id=project.id,

            event_bus=container.event_bus,

        )

        return JSONResponse(

            status_code=202,

            content={"job_id": job.id, "status": job.status, "project_id": project.id},

        )

    project = await usecase.execute(title=req.title, source_uri=req.source_uri, tenant_id=auth_ctx.tenant_id)

    body = _project_summary(project)  # 同步响应保持原字段并补充摘要

    return {

        "project_id": body["project_id"],

        "title": body["title"],

        "status": body["status"],

        "analysis_mode": getattr(analyzer, "mode", settings.resolved_asr_mode()),

        "transcript_segments": body["transcript_segments"],

        "highlights": body["highlights"],

    }





# 项目列表

@router.get("/projects")

async def list_projects(

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    projects = await container.bundle.videoclip.list_projects(auth_ctx.tenant_id)  # 本租户项目

    return {"projects": [_project_summary(item) for item in projects]}





# 项目详情

@router.get("/projects/{project_id}")

async def get_project(

    project_id: str,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    project = await container.bundle.videoclip.get_by_id(project_id, tenant_id=auth_ctx.tenant_id)  # 租户内查询

    if project is None:

        raise HTTPException(status_code=404, detail="项目不存在")

    return _project_summary(project)





# 生成平台适配切片

@router.post("/projects/{project_id}/clip")

async def generate_clip(

    project_id: str,

    req: ClipRequest,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    if req.async_run:  # 异步入队

        job = await container.bundle.jobs.enqueue(

            tenant_id=auth_ctx.tenant_id,

            topic="videoclip.clip",

            payload={"project_id": project_id, "platform": req.platform},

            resource_id=project_id,

            event_bus=container.event_bus,

        )

        return JSONResponse(status_code=202, content={"job_id": job.id, "status": job.status, "project_id": project_id})

    usecase = GenerateClipUseCase(container.bundle.videoclip, FfmpegRunner())  # 用例

    try:

        result = await usecase.execute(project_id, req.platform, tenant_id=auth_ctx.tenant_id)

        if isinstance(result, dict):

            result.setdefault("ffmpeg_mode", settings.resolved_ffmpeg_mode())

        return result

    except ValueError as exc:

        raise HTTPException(status_code=400, detail=str(exc)) from exc
