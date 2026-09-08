"""Harness 评测底座 - 批量评测 API 与报告输出."""





from pathlib import Path  # 导入路径

from typing import Any  # 导入类型注解





from fastapi import APIRouter, Depends, HTTPException  # 导入路由与依赖注入

from pydantic import BaseModel, Field  # 导入请求模型





from app.composition import Container, get_container  # 导入依赖容器

from app.infra.harness.baseline import BaselineStore  # 导入基线存储

from app.infra.harness.reporter import EvalReporter  # 导入报告器

from app.infra.harness.runner import EvalRunner, default_cases_path, run_evaluation  # 导入评测运行器





router = APIRouter(prefix="/eval", tags=["harness"])  # Harness 评测路由器





# 批量评测请求体

class EvalBatchRequest(BaseModel):

    case_ids: list[str] | None = Field(default=None, description="指定用例 ID，空则全量")  # 可选用例过滤

    save_report: bool = Field(default=True, description="是否持久化报告")  # 是否写报告

    compare_baseline: bool = Field(default=True, description="是否与基线对比")  # 是否回归对比





# 设置基线请求体

class BaselineSaveRequest(BaseModel):

    run_id: str | None = Field(default=None, description="以某次 run 为基线，空则用最新报告")  # 可选 run_id





# 构造 EvalRunner 实例

def _build_runner(container: Container, cases_path: Path | None = None) -> EvalRunner:

    return EvalRunner(container, cases_path or default_cases_path())  # 默认 cases.yaml





# 触发一次全量回归评测并返回汇总报告

@router.post("/run")

async def eval_run(container: Container = Depends(get_container)):

    return await run_evaluation(container)  # 执行全量评测





# 批量评测：支持按 case_ids 过滤

@router.post("/batch")

async def eval_batch(req: EvalBatchRequest, container: Container = Depends(get_container)):

    return await run_evaluation(

        container,

        case_ids=req.case_ids,

        save_report=req.save_report,

        compare_baseline=req.compare_baseline,

    )





# 读取当前回归基线

@router.get("/baseline")

async def eval_get_baseline():

    baseline = BaselineStore().load_baseline()  # 读取基线

    if baseline is None:  # 尚无基线

        raise HTTPException(status_code=404, detail="尚无回归基线")

    return baseline





# 将最新报告或指定 run 设为回归基线

@router.post("/baseline")

async def eval_save_baseline(req: BaselineSaveRequest, container: Container = Depends(get_container)):

    reporter = EvalReporter()  # 报告读取器

    if req.run_id:  # 指定 run_id

        report = reporter.load_run(req.run_id)

    else:

        report = reporter.load_latest()  # 使用最新报告



    if report is None:  # 无可用报告

        raise HTTPException(status_code=404, detail="找不到可固化为基线的评测报告")



    saved = BaselineStore().save_baseline(report)  # 写入基线

    return {"status": "ok", "baseline": saved}





# 读取最新评测报告

@router.get("/reports/latest")

async def eval_latest_report():

    report = EvalReporter().load_latest()  # 读取 latest

    if report is None:

        raise HTTPException(status_code=404, detail="尚无评测报告")

    return report





# 按 run_id 读取历史评测报告

@router.get("/reports/{run_id}")

async def eval_report_by_id(run_id: str):

    report = EvalReporter().load_run(run_id)  # 按 ID 读取

    if report is None:

        raise HTTPException(status_code=404, detail=f"报告不存在: {run_id}")

    return report





# 趋势对比：最新报告 vs 基线

@router.get("/trend")

async def eval_trend():

    reporter = EvalReporter()  # 报告器

    baseline_store = BaselineStore()  # 基线存储

    latest = reporter.load_latest()  # 最新报告

    if latest is None:

        raise HTTPException(status_code=404, detail="尚无评测报告，请先 POST /eval/run")

    trend: dict[str, Any] = baseline_store.compare(latest)  # 对比趋势

    trend["latest_run_id"] = latest.get("run_id")  # 附加最新 run_id

    trend["latest_pass_rate"] = latest.get("pass_rate")  # 附加最新通过率

    return trend

