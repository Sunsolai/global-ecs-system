"""行业配置包 API - 查询当前行业、列表与 UI 引导."""



from fastapi import APIRouter  # 导入路由

from pydantic import BaseModel  # 导入请求体模型



from app.composition import get_container  # 导入容器读取

from app.config import settings  # 导入全局配置

from app.infra.industry import list_available_industries  # 导入行业列表





router = APIRouter(prefix="/industry", tags=["industry"])  # 行业配置路由





# 切换行业请求体（需重启服务生效）

class SwitchIndustryRequest(BaseModel):

    industry_id: str  # 目标行业包 id





# 列出所有可用行业包

@router.get("/list")

async def list_industries():

    root = settings.industry_dir

    ids = list_available_industries(root)

    return {"industries": ids, "active": settings.industry_id}





# 返回当前激活行业包摘要

@router.get("/current")

async def current_industry():

    container = get_container()

    return container.industry.to_summary()





# 返回当前行业 UI 引导（欢迎语与快捷问题）

@router.get("/ui")

async def industry_ui():

    container = get_container()

    hints = container.industry.ui_hints

    return {

        "industry_id": container.industry.id,

        "display_name": container.industry.display_name,

        "brand_name": container.industry.brand_name,

        **container.industry.branding,

        "welcome_message": hints.get("welcome_message", ""),

        "quick_questions": hints.get("quick_questions", []),

    }





# 查询指定行业包摘要（不切换，只读预览）

@router.get("/{industry_id}")

async def preview_industry(industry_id: str):

    from app.infra.industry import load_industry  # 延迟导入

    pkg = load_industry(industry_id, settings.industry_dir)

    return pkg.to_summary()
