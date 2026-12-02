"""CLI 入口."""



import argparse  # 导入命令行参数解析

import asyncio  # 导入异步 IO

import uuid  # 导入 UUID 生成



from rich.console import Console  # 导入 Rich 控制台

from rich.panel import Panel  # 导入 Rich 面板组件

from rich.table import Table  # 导入 Rich 表格组件



from app.composition import create_container  # 导入依赖容器工厂

from app.config import settings  # 导入全局配置

from app.infra.context import RequestContext  # 导入请求上下文

from app.infra.harness.runner import run_evaluation  # 导入评测入口



console = Console()  # 创建 Rich 控制台实例





# 运行单次 CLI 对话并格式化输出

async def run_chat(message: str, user_id: str = "default") -> None:

    container = await create_container()  # 初始化依赖容器

    session_id = str(uuid.uuid4())  # 生成新会话 ID

    console.print(Panel(f"[bold]用户:[/bold] {message}", title=container.industry.branding.get("cli_title", "Agent Concierge")))  # 行业包 CLI 标题

    ctx = RequestContext(user_id=user_id, session_id=session_id)  # 构造 CLI 请求上下文

    result = await container.orchestrator.run(ctx, message)  # 调用编排器

    console.print(Panel(result.answer, title="Agent 回复", border_style="green"))  # 打印 Agent 回复

    if result.product_cards:  # 有商品卡片时

        table = Table(title="商品卡片")  # 创建表格

        table.add_column("标题")  # 添加标题列

        table.add_column("价格")  # 添加价格列

        table.add_column("平台")  # 添加平台列

        for c in result.product_cards[:5]:  # 最多展示 5 条

            table.add_row(c["title"], str(c["price"]), c.get("platform", ""))  # 填充行

        console.print(table)  # 打印表格

    if result.tool_trace:  # 有工具调用轨迹时

        table = Table(title="工具调用")  # 创建工具表格

        table.add_column("工具")  # 工具名列

        table.add_column("状态")  # 状态列

        for t in result.tool_trace:  # 遍历工具调用

            table.add_row(t["tool"], t["status"])  # 填充行

        console.print(table)  # 打印表格

    console.print(f"[dim]路由: {result.metadata.get('routing', 'direct')} | 迭代: {result.iterations}[/dim]")  # 打印路由与迭代信息





# 运行评测命令并展示结果表格

async def run_eval_cmd(*, advisory_only: bool = False, suite_mode: str | None = None) -> None:

    container = await create_container()  # 初始化容器

    if advisory_only:

        report = await run_evaluation(container, suite=False)

    else:

        report = await run_evaluation(
            container,
            suite=True,
            suite_mode=suite_mode or settings.eval_suite,
        )

    title = "advisory 评测" if advisory_only else "全套件评测"

    table = Table(title=f"{title} ({report['passed']}/{report['total']} 通过)")  # 创建结果表

    table.add_column("上下文")  # 上下文列

    table.add_column("用例")  # 用例 ID 列

    table.add_column("结果")  # 通过/失败列

    table.add_column("检查")  # 检查项列

    for item in report["results"]:  # 遍历每条结果

        status = "[green]PASS[/green]" if item["passed"] else "[red]FAIL[/red]"  # 着色状态

        checks = ", ".join(f"{k}={'OK' if v else 'X'}" for k, v in item.get("checks", {}).items())  # 格式化检查项

        table.add_row(item.get("context", "advisory"), item["case_id"], status, checks or "-")  # 添加行

    console.print(table)  # 打印表格

    console.print(f"通过率: [bold]{report['pass_rate']}%[/bold]")  # 打印通过率

    by_context = report.get("by_context") or {}

    if by_context:

        ctx_table = Table(title="按上下文汇总")

        ctx_table.add_column("上下文")

        ctx_table.add_column("通过/总数")

        ctx_table.add_column("通过率")

        for ctx, stats in sorted(by_context.items()):

            ctx_table.add_row(ctx, f"{stats['passed']}/{stats['total']}", f"{stats['pass_rate']}%")

        console.print(ctx_table)

    regression = report.get("regression") or {}  # 回归趋势

    if regression.get("has_baseline"):

        delta = regression.get("delta_pass_rate", 0)

        color = "red" if regression.get("regressed") else "green"

        console.print(f"基线对比: [{color}]{regression.get('message')} (Δ{delta}%)[/{color}]")

    elif regression:

        console.print(f"[dim]{regression.get('message', '')}[/dim]")





# CLI 主入口：解析子命令并分发

def main() -> None:

    parser = argparse.ArgumentParser(description="Globex 跨境电商 Agent v2.0")  # 创建参数解析器

    sub = parser.add_subparsers(dest="command")  # 子命令组

    chat_p = sub.add_parser("chat")  # chat 子命令

    chat_p.add_argument("message")  # 用户消息 positional 参数

    chat_p.add_argument("--user-id", default="default")  # 可选用户 ID

    eval_p = sub.add_parser("eval")  # eval 子命令

    eval_p.add_argument("--advisory-only", action="store_true", help="仅跑 advisory 5 条用例")  # 兼容旧版

    eval_p.add_argument("--suite", choices=["smoke", "full", "industry", "golden"], help="套件模式")

    sub.add_parser("migrate")  # migrate 子命令：仅执行数据库迁移

    sub.add_parser("serve")  # serve 子命令

    sub.add_parser("worker")  # worker 子命令

    args = parser.parse_args()  # 解析命令行



    if args.command == "chat":  # 对话模式

        asyncio.run(run_chat(args.message, args.user_id))

    elif args.command == "eval":  # 评测模式

        asyncio.run(run_eval_cmd(
            advisory_only=getattr(args, "advisory_only", False),
            suite_mode=getattr(args, "suite", None),
        ))

    elif args.command == "migrate":  # 迁移模式：多副本部署时由发布流程单独执行

        from app.infra.persistence.migrator import run_migrations  # 延迟导入迁移入口

        asyncio.run(run_migrations(settings.db_url))  # 升级数据库至最新版本

        console.print("[green]数据库已迁移至最新版本[/green]")  # 打印完成提示

    elif args.command == "serve":  # 启动 API 服务

        import uvicorn  # 延迟导入 ASGI 服务器

        uvicorn.run("app.presentation.asgi:app", host=settings.host, port=settings.port)

    elif args.command == "worker":  # 启动 Worker

        from app.worker import main as worker_main  # 延迟导入 Worker 主函数

        asyncio.run(worker_main())

    else:  # 未指定子命令

        parser.print_help()  # 打印帮助





if __name__ == "__main__":  # 脚本直接运行入口

    main()  # 调用 CLI 主函数


