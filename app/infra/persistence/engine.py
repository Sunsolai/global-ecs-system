"""持久化内核 - 异步引擎、连接池与方言适配（SQLite / PostgreSQL）."""



from contextlib import asynccontextmanager  # 导入异步上下文管理器装饰器

from typing import Any, AsyncIterator  # 导入类型注解



from sqlalchemy import event, text  # 导入事件钩子与文本 SQL

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine  # 导入异步引擎与会话

from sqlalchemy.pool import StaticPool  # 导入静态连接池（内存库专用）



from app.infra.persistence.base import Base  # 导入声明式基类





# 将异步数据库 URL 转换为同步等价 URL，供 Alembic 迁移使用

def to_sync_url(url: str) -> str:

    """将异步数据库 URL 转换为同步等价 URL，供 Alembic 迁移使用."""

    replacements = {  # 异步驱动到同步驱动的映射

        "+aiosqlite": "",

        "+asyncpg": "+psycopg",

        "+aiomysql": "+pymysql",

    }

    for async_driver, sync_driver in replacements.items():  # 逐个尝试替换

        if async_driver in url:

            return url.replace(async_driver, sync_driver)

    return url  # 本身已是同步 URL 时原样返回





# 判定 URL 是否指向 SQLite 方言

def is_sqlite(url: str) -> bool:

    return url.startswith("sqlite")  # SQLite URL 以 sqlite 开头





# 数据库门面：持有异步引擎与会话工厂，并按方言应用连接池与 PRAGMA 调优

class Database:

    """数据库门面：持有异步引擎与会话工厂，并按方言应用连接池与 PRAGMA 调优."""



    # 依据 URL 方言构建带连接池配置的异步引擎

    def __init__(

        self,

        url: str,  # 异步数据库连接 URL

        *,

        echo: bool = False,  # 是否回显 SQL

        pool_size: int = 10,  # 连接池常驻连接数（非 SQLite 生效）

        max_overflow: int = 20,  # 连接池溢出连接数（非 SQLite 生效）

        pool_recycle: int = 1800,  # 连接回收秒数，规避服务端主动断连

        busy_timeout_ms: int = 5000,  # SQLite 写锁等待毫秒数

    ) -> None:

        self.url = url  # 保存连接 URL

        self._sqlite = is_sqlite(url)  # 记录是否为 SQLite 方言



        kwargs: dict[str, Any] = {"echo": echo, "future": True, "pool_pre_ping": True}  # 引擎通用参数

        if self._sqlite:  # SQLite 沿用驱动默认连接池，并发由 WAL 与 busy_timeout 兜底，不套用服务端池参数

            if ":memory:" in url:  # 内存库必须共享同一连接，否则每次连接都是新库

                kwargs["poolclass"] = StaticPool

                kwargs["connect_args"] = {"check_same_thread": False}

        else:  # PostgreSQL 等服务端数据库启用队列连接池

            kwargs["pool_size"] = pool_size

            kwargs["max_overflow"] = max_overflow

            kwargs["pool_recycle"] = pool_recycle



        self.engine: AsyncEngine = create_async_engine(url, **kwargs)  # 创建异步引擎

        self.session_factory = async_sessionmaker(  # 创建异步会话工厂

            self.engine,

            class_=AsyncSession,

            expire_on_commit=False,  # 提交后不过期对象，避免访问属性触发额外 IO

            autoflush=False,  # 关闭自动 flush，由仓储显式控制写入时机

        )



        if self._sqlite:  # SQLite 需要逐连接设置 PRAGMA

            self._install_sqlite_pragmas(busy_timeout_ms)



    # 为每条 SQLite 连接开启 WAL 与外键约束，缓解 app 与 worker 并发写锁

    def _install_sqlite_pragmas(self, busy_timeout_ms: int) -> None:

        @event.listens_for(self.engine.sync_engine, "connect")

        def _set_pragmas(dbapi_conn, _record):  # 连接建立时执行 PRAGMA

            cursor = dbapi_conn.cursor()  # 获取游标

            cursor.execute("PRAGMA journal_mode=WAL")  # 开启 WAL，读写不互相阻塞

            cursor.execute("PRAGMA foreign_keys=ON")  # 启用外键约束

            cursor.execute("PRAGMA synchronous=NORMAL")  # WAL 下的推荐同步级别

            cursor.execute(f"PRAGMA busy_timeout={busy_timeout_ms}")  # 写锁等待而非立即报错

            cursor.close()  # 关闭游标



    # 打开一个自动关闭的异步会话（不自动提交，由调用方决定事务边界）

    @asynccontextmanager

    async def session(self) -> AsyncIterator[AsyncSession]:

        async with self.session_factory() as session:  # 创建会话并在退出时关闭

            yield session  # 交给调用方使用



    # 依据 ORM 元数据直接建表，仅用于开发与测试，生产走 Alembic 迁移

    async def create_all(self) -> None:

        async with self.engine.begin() as conn:  # 开启事务连接

            await conn.run_sync(Base.metadata.create_all)  # 同步执行建表



    # 探活：执行一条最小查询确认连接可用

    async def ping(self) -> bool:

        try:

            async with self.engine.connect() as conn:  # 建立连接

                await conn.execute(text("SELECT 1"))  # 执行探活查询

            return True  # 连接正常

        except Exception:

            return False  # 连接异常



    # 释放连接池资源

    async def dispose(self) -> None:

        await self.engine.dispose()  # 关闭全部池内连接
