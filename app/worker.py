"""Worker 入口 - 异步任务消费（Stream 队列占位）."""



import asyncio  # 导入异步 IO 模块

import logging  # 导入日志模块



from app.composition import create_container  # 导入依赖容器工厂



logging.basicConfig(level=logging.INFO)  # 配置根日志级别为 INFO

logger = logging.getLogger("globex.worker")  # 获取 Worker 专用日志记录器





# Worker 主协程：启动容器并周期性心跳

async def main() -> None:

    container = await create_container()  # 初始化依赖容器

    logger.info("Globex worker started (poll mode placeholder)")  # 记录 Worker 启动日志

    while True:  # 无限循环保持 Worker 常驻

        await asyncio.sleep(5)  # 每 5 秒休眠一次

        logger.debug("worker heartbeat | metrics=%s", container.metrics.snapshot())  # 输出心跳与指标快照





if __name__ == "__main__":  # 脚本直接运行时入口

    asyncio.run(main())  # 运行异步主协程


