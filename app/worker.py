"""Worker 入口 - 消费平台异步任务."""



import asyncio  # 导入异步 IO 模块

import logging  # 导入日志模块



from app.composition import create_container, set_container  # 导入依赖容器工厂

from app.config import settings  # 导入配置

from app.infra.jobs.runner import drain_once  # 导入一轮消费





logging.basicConfig(level=logging.INFO)  # 配置根日志级别为 INFO

logger = logging.getLogger("globex.worker")  # 获取 Worker 专用日志记录器





# Worker 主协程：装配容器并持续消费队列

async def main() -> None:

    container = await create_container()  # 初始化依赖容器

    set_container(container)  # 供处理函数中的依赖读取

    logger.info("Globex worker started | store=%s", settings.context_store)  # 记录启动

    try:

        while True:  # 持续消费

            processed = await drain_once(container)  # 处理一轮事件与 pending 任务

            if processed:  # 有实际执行时记录

                logger.info("worker drained %s jobs", processed)

            await asyncio.sleep(settings.worker_poll_interval)  # 轮询间隔

    finally:

        await container.dispose()  # 释放连接池





if __name__ == "__main__":  # 脚本直接运行时入口

    asyncio.run(main())  # 运行异步主协程
