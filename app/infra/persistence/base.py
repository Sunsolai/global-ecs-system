"""持久化内核 - 声明式基类、命名约定与审计字段."""



from datetime import datetime, timezone  # 导入日期时间与 UTC 时区



from sqlalchemy import DateTime, MetaData, func  # 导入列类型、元数据与 SQL 函数

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column  # 导入声明式基类与映射工具



# 约束命名约定：保证 Alembic 自动生成的迁移在各方言下命名稳定，也让 SQLite 的批量 ALTER 可用

NAMING_CONVENTION = {

    "ix": "ix_%(table_name)s_%(column_0_N_name)s",  # 普通索引命名模板

    "uq": "uq_%(table_name)s_%(column_0_N_name)s",  # 唯一约束命名模板

    "ck": "ck_%(table_name)s_%(constraint_name)s",  # 检查约束命名模板

    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",  # 外键命名模板

    "pk": "pk_%(table_name)s",  # 主键命名模板

}





# 全局声明式基类：所有上下文的 ORM 模型共享同一份 MetaData，便于统一迁移

class Base(DeclarativeBase):

    """全局声明式基类：所有上下文的 ORM 模型共享同一份 MetaData，便于统一迁移."""



    metadata = MetaData(naming_convention=NAMING_CONVENTION)  # 应用命名约定的元数据





# 返回当前 UTC 时间，作为审计字段的 Python 侧默认值

def utcnow() -> datetime:

    return datetime.now(timezone.utc)  # 带时区的当前时间





# 审计字段混入：为模型统一提供创建时间与更新时间

class TimestampMixin:

    """审计字段混入：为模型统一提供创建时间与更新时间."""



    created_at: Mapped[datetime] = mapped_column(  # 记录创建时间

        DateTime(timezone=True),

        nullable=False,

        default=utcnow,

        server_default=func.now(),

    )

    updated_at: Mapped[datetime] = mapped_column(  # 记录最后更新时间

        DateTime(timezone=True),

        nullable=False,

        default=utcnow,

        onupdate=utcnow,

        server_default=func.now(),

    )
