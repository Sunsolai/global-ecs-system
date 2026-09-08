"""持久化内核 - Alembic 迁移的编程式入口."""



import asyncio  # 导入异步 IO 模块

import logging  # 导入日志模块

from pathlib import Path  # 导入路径处理模块



from alembic import command  # 导入 Alembic 命令接口

from alembic.config import Config  # 导入 Alembic 配置对象



from app.infra.persistence.engine import to_sync_url  # 导入异步转同步 URL 工具



logger = logging.getLogger("globex.migrations")  # 迁移专用日志记录器





# 定位项目根目录下的 alembic.ini 与 migrations 目录

def _build_config(db_url: str) -> Config:

    project_root = Path(__file__).resolve().parents[3]  # 从 app/infra/persistence/ 回溯到项目根

    cfg = Config(str(project_root / "alembic.ini"))  # 加载 Alembic 配置文件

    cfg.set_main_option("script_location", str(project_root / "migrations"))  # 显式指定脚本目录，避免受工作目录影响

    cfg.set_main_option("sqlalchemy.url", to_sync_url(db_url))  # 迁移统一走同步驱动

    return cfg  # 返回配置对象





# 同步执行迁移至最新版本（阻塞，需在独立线程中调用）

def upgrade_to_head(db_url: str) -> None:

    """同步执行迁移至最新版本（阻塞，需在独立线程中调用）."""

    command.upgrade(_build_config(db_url), "head")  # 升级到最新修订版本





# 异步包装：在工作线程中执行迁移，避免阻塞事件循环且规避嵌套事件循环问题

async def run_migrations(db_url: str) -> None:

    """异步包装：在工作线程中执行迁移，避免阻塞事件循环且规避嵌套事件循环问题."""

    await asyncio.to_thread(upgrade_to_head, db_url)  # 在线程池中运行同步迁移

    logger.info("database migrated to head | url=%s", _mask(db_url))  # 记录迁移完成





# 掩去连接串中的密码，避免日志泄露凭据

def _mask(url: str) -> str:

    if "@" not in url or "://" not in url:  # 无凭据的连接串直接返回

        return url

    scheme, rest = url.split("://", 1)  # 拆出协议头

    creds, host = rest.split("@", 1)  # 拆出凭据与主机

    user = creds.split(":", 1)[0]  # 仅保留用户名

    return f"{scheme}://{user}:***@{host}"  # 拼回掩码后的连接串
