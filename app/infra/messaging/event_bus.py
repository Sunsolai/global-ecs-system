"""Redis Stream 事件总线（无 Redis 时降级内存队列）."""



import asyncio  # 导入异步 IO

import json  # 导入 JSON 序列化

import time  # 导入时间模块

import uuid  # 导入 UUID

from collections import defaultdict, deque  # 导入默认字典与双端队列

from dataclasses import dataclass, field  # 导入数据类

from typing import Any, AsyncIterator  # 导入类型注解





# 单条事件消息结构

@dataclass

class EventMessage:

    topic: str  # 主题 / Stream 键

    payload: dict[str, Any]  # 事件负载

    message_id: str = field(default_factory=lambda: uuid.uuid4().hex[:16])  # 消息 ID

    timestamp: float = field(default_factory=time.time)  # 时间戳





# 进程内内存事件总线，用于无 Redis 或降级场景

class MemoryEventBus:

    # 初始化空队列表

    def __init__(self, max_len: int = 10000) -> None:

        self.max_len = max_len  # 每个 topic 最大保留条数

        self._streams: dict[str, deque[EventMessage]] = defaultdict(deque)  # topic -> 消息队列

        self._lock = asyncio.Lock()  # 并发锁



    # 发布一条消息到内存 Stream

    async def publish(self, topic: str, payload: dict[str, Any]) -> EventMessage:

        msg = EventMessage(topic=topic, payload=payload)  # 构造消息

        async with self._lock:  # 加锁写入

            stream = self._streams[topic]  # 取 topic 队列

            stream.append(msg)  # 追加消息

            while len(stream) > self.max_len:  # 超出上限时丢弃最旧

                stream.popleft()

        return msg  # 返回已发布消息



    # 从内存 Stream 读取消息（测试与 Worker 占位消费）

    async def read(

        self,

        topic: str,  # 主题

        last_id: str | None = None,  # 上次读到的 message_id

        count: int = 100,  # 最多读取条数

    ) -> list[EventMessage]:

        async with self._lock:  # 加锁读取

            stream = list(self._streams.get(topic, []))  # 拷贝当前队列

        if last_id:  # 增量读取：跳过已读及之前

            seen = False

            filtered: list[EventMessage] = []

            for msg in stream:

                if seen:

                    filtered.append(msg)

                elif msg.message_id == last_id:

                    seen = True

            stream = filtered

        return stream[:count]  # 截断返回



    # 异步迭代订阅内存 Stream（简易 long-poll）

    async def subscribe(

        self,

        topic: str,  # 主题

        poll_interval: float = 0.5,  # 轮询间隔秒

    ) -> AsyncIterator[EventMessage]:

        last_id: str | None = None  # 上次消费 ID

        while True:  # 持续消费

            batch = await self.read(topic, last_id=last_id)  # 读增量

            for msg in batch:

                last_id = msg.message_id  # 更新游标

                yield msg  # 产出消息

            await asyncio.sleep(poll_interval)  # 无新消息时休眠





# Redis Stream 实现（live 模式）

class RedisStreamEventBus:

    # 连接 Redis 并保存 Stream 配置

    def __init__(self, redis_url: str, max_len: int = 10000) -> None:

        import redis.asyncio as aioredis  # 延迟导入 Redis 异步客户端



        self._redis = aioredis.from_url(redis_url)  # 创建连接

        self.max_len = max_len  # XADD MAXLEN 上限



    # 发布到 Redis Stream

    async def publish(self, topic: str, payload: dict[str, Any]) -> EventMessage:

        msg = EventMessage(topic=topic, payload=payload)  # 构造消息

        data = {

            "message_id": msg.message_id,

            "payload": json.dumps(payload, ensure_ascii=False),

            "timestamp": str(msg.timestamp),

        }

        await self._redis.xadd(topic, data, maxlen=self.max_len, approximate=True)  # 写入 Stream

        return msg  # 返回消息



    # 从 Redis Stream 批量读取

    async def read(

        self,

        topic: str,

        last_id: str = "0-0",

        count: int = 100,

    ) -> list[EventMessage]:

        rows = await self._redis.xread({topic: last_id}, count=count, block=1)  # XREAD

        messages: list[EventMessage] = []  # 结果列表

        for _stream, entries in rows or []:  # 遍历 Stream

            for entry_id, fields in entries:

                raw = fields.get(b"payload") or fields.get("payload")  # 兼容 bytes/str

                if isinstance(raw, bytes):

                    raw = raw.decode("utf-8")

                payload = json.loads(raw) if raw else {}

                messages.append(

                    EventMessage(

                        topic=topic,

                        payload=payload,

                        message_id=str(entry_id),

                    )

                )

        return messages  # 返回列表





# 事件总线门面：Redis 优先，失败或未配置时降级内存

class EventBus:

    """Redis Stream 事件总线，无 Redis 时自动降级内存实现."""



    # 初始化双后端

    def __init__(self, redis_url: str = "", stream_max_len: int = 10000) -> None:

        self._memory = MemoryEventBus(max_len=stream_max_len)  # 内存降级

        self._redis: RedisStreamEventBus | None = None  # Redis 实现

        self.mode = "memory"  # 当前模式标识

        if redis_url:  # 配置了 Redis

            try:

                self._redis = RedisStreamEventBus(redis_url, max_len=stream_max_len)  # 尝试连接

                self.mode = "redis"  # 标记 live 模式

            except Exception:

                self._redis = None  # 连接失败降级

                self.mode = "memory"



    # 发布事件：双写内存（保证本地可观测）+ Redis（如可用）

    async def publish(self, topic: str, payload: dict[str, Any]) -> EventMessage:

        msg = await self._memory.publish(topic, payload)  # 始终写内存

        if self._redis:  # Redis 可用时同步写入

            try:

                await self._redis.publish(topic, payload)

            except Exception:

                pass  # Redis 失败不影响主流程

        return msg  # 返回内存侧消息



    # 读取事件：优先 Redis，否则读内存

    async def read(self, topic: str, last_id: str | None = None, count: int = 100) -> list[EventMessage]:

        if self._redis:  # Redis 模式

            try:

                redis_id = last_id if last_id and "-" in last_id else "0-0"  # Redis entry id 格式

                rows = await self._redis.read(topic, last_id=redis_id, count=count)

                if rows:

                    return rows

            except Exception:

                pass  # 失败降级内存

        return await self._memory.read(topic, last_id=last_id, count=count)  # 内存读取



    # 返回当前运行模式

    @property

    def backend_mode(self) -> str:

        return self.mode  # memory | redis
