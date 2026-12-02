"""平台任务查询."""



from fastapi import APIRouter, Depends, HTTPException  # 导入路由与异常



from app.composition import Container, get_container  # 导入容器

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.security.dependencies import get_auth_context  # 导入鉴权





router = APIRouter(tags=["jobs"])  # 任务路由器





# 按当前租户查询任务

@router.get("/jobs/{job_id}")

async def get_job(

    job_id: str,

    auth_ctx: RequestContext = Depends(get_auth_context),

    container: Container = Depends(get_container),

):

    job = await container.bundle.jobs.get(auth_ctx.tenant_id, job_id)  # 租户内查询

    if job is None:  # 不存在或不属于本租户

        raise HTTPException(status_code=404, detail="任务不存在")

    return {

        "job_id": job.id,

        "topic": job.topic,

        "status": job.status,

        "attempts": job.attempts,

        "result": job.result,

        "error": job.error,

        "resource_id": job.resource_id,

    }
