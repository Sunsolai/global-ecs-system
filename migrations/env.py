"""Alembic 迁移环境 - 从应用配置派生同步连接串，聚合各上下文 ORM 元数据."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.config import settings
from app.infra.persistence.base import Base
from app.infra.persistence.engine import is_sqlite, to_sync_url

# 导入各限界上下文的 ORM 模型，使其注册到共享 MetaData 后才能被 autogenerate 感知
import app.contexts.advisory.infrastructure.persistence.models  # noqa: F401
import app.contexts.assessment.infrastructure.persistence.models  # noqa: F401
import app.contexts.creative.infrastructure.persistence.models  # noqa: F401
import app.contexts.dataplatform.infrastructure.persistence.models  # noqa: F401
import app.contexts.finetune.infrastructure.persistence.models  # noqa: F401
import app.contexts.knowledge.infrastructure.persistence.models  # noqa: F401
import app.contexts.sdd.infrastructure.persistence.models  # noqa: F401
import app.contexts.videoclip.infrastructure.persistence.models  # noqa: F401
import app.infra.jobs.models  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# 迁移使用同步驱动：异步驱动对 Alembic 无收益，且同步路径更稳定
SYNC_URL = to_sync_url(settings.db_url)
config.set_main_option("sqlalchemy.url", SYNC_URL)

target_metadata = Base.metadata


def _configure(**kwargs) -> None:
    """统一迁移上下文配置：SQLite 需要批量模式才能执行 ALTER。"""
    context.configure(
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
        render_as_batch=is_sqlite(SYNC_URL),
        **kwargs,
    )


def run_migrations_offline() -> None:
    """离线模式：仅生成 SQL 脚本，不建立数据库连接。"""
    _configure(url=SYNC_URL, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：建立同步连接并执行迁移。"""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        _configure(connection=connection)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
