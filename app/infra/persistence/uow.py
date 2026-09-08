"""持久化内核 - 工作单元与事务边界."""



from contextlib import asynccontextmanager  # 导入异步上下文管理器装饰器

from contextvars import ContextVar  # 导入上下文变量

from typing import AsyncIterator  # 导入异步迭代器类型注解



from sqlalchemy.ext.asyncio import AsyncSession  # 导入异步会话类型



from app.infra.persistence.engine import Database  # 导入数据库门面



_ambient: ContextVar[AsyncSession | None] = ContextVar("globex_db_session", default=None)  # 当前协程绑定的环境事务会话





# 读取当前环境事务会话，不存在时返回 None

def current_session() -> AsyncSession | None:

    return _ambient.get()  # 取上下文变量中的会话





# 工作单元：在其作用域内的所有仓储操作共享同一事务，退出时统一提交或回滚

class UnitOfWork:

    """工作单元：在其作用域内的所有仓储操作共享同一事务，退出时统一提交或回滚."""



    # 注入数据库门面

    def __init__(self, db: Database) -> None:

        self._db = db  # 保存数据库门面

        self._session: AsyncSession | None = None  # 本次工作单元持有的会话

        self._token = None  # 上下文变量重置令牌



    # 进入工作单元：创建会话并绑定为环境事务

    async def __aenter__(self) -> AsyncSession:

        self._session = self._db.session_factory()  # 创建新会话

        self._token = _ambient.set(self._session)  # 绑定为当前协程的环境事务

        return self._session  # 返回会话供直接使用



    # 退出工作单元：无异常则提交，有异常则回滚，最后释放会话与绑定

    async def __aexit__(self, exc_type, exc, tb) -> bool:

        assert self._session is not None  # 进入过 __aenter__ 才会到达此处

        try:

            if exc_type is None:  # 作用域内无异常

                await self._session.commit()  # 提交事务

            else:

                await self._session.rollback()  # 回滚事务

        finally:

            await self._session.close()  # 关闭会话释放连接

            if self._token is not None:  # 解除环境事务绑定

                _ambient.reset(self._token)

            self._session = None  # 清空引用

            self._token = None  # 清空令牌

        return False  # 不吞掉异常，交由上层处理





# 仓储内部使用：存在环境事务则加入，否则开启一次自治事务

@asynccontextmanager

async def transactional_session(db: Database) -> AsyncIterator[AsyncSession]:

    """仓储内部使用：存在环境事务则加入，否则开启一次自治事务."""

    ambient = current_session()  # 探测是否处于工作单元作用域内

    if ambient is not None:  # 加入既有事务，由工作单元统一提交

        yield ambient

        return



    session = db.session_factory()  # 无环境事务时自建会话

    try:

        yield session  # 交给仓储使用

        await session.commit()  # 自治事务立即提交

    except Exception:

        await session.rollback()  # 出错时回滚

        raise  # 向上抛出异常

    finally:

        await session.close()  # 关闭会话释放连接
