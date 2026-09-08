"""缓存层 - Redis 优先，内存降级."""



import asyncio  # 导入异步 IO 模块

import time  # 导入时间模块

from typing import Any  # 导入任意类型注解





# 进程内内存缓存，带 TTL 过期

class MemoryCache:

    # 初始化 TTL 与空存储

    def __init__(self, ttl: int = 300) -> None:

        self.ttl = ttl  # 默认过期秒数

        self._store: dict[str, tuple[Any, float]] = {}  # key -> (值, 过期单调时间)

        self._lock = asyncio.Lock()  # 异步互斥锁



    # 读取缓存，过期则删除并返回 None

    async def get(self, key: str) -> Any | None:

        async with self._lock:  # 加锁保证并发安全

            item = self._store.get(key)  # 查找键

            if not item:  # 不存在

                return None

            val, exp = item  # 解包值与过期时间

            if time.monotonic() > exp:  # 已过期

                del self._store[key]  # 删除过期项

                return None

            return val  # 返回有效值



    # 写入缓存并设置过期时间

    async def set(self, key: str, value: Any) -> None:

        async with self._lock:  # 加锁

            self._store[key] = (value, time.monotonic() + self.ttl)  # 存储值与过期时间点





# 语义缓存 + Embedding 缓存，Redis 不可用时降级内存

class CacheBackend:

    """语义缓存 + Embedding 缓存，Redis 不可用时降级内存."""



    # 初始化 TTL、内存缓存及可选 Redis 客户端

    def __init__(self, redis_url: str = "", ttl: int = 300) -> None:

        self.ttl = ttl  # 缓存 TTL 秒数

        self._memory = MemoryCache(ttl)  # 内存降级缓存

        self._redis = None  # Redis 客户端，默认可选

        if redis_url:  # 配置了 Redis URL

            try:

                import redis.asyncio as aioredis  # 导入异步 Redis 客户端

                self._redis = aioredis.from_url(redis_url)  # 创建连接

            except Exception:

                self._redis = None  # 连接失败则仅用内存



    # 读取缓存：优先 Redis，失败或未配置则读内存

    async def get(self, key: str) -> Any | None:

        if self._redis:  # Redis 可用

            try:

                val = await self._redis.get(key)  # 从 Redis 读取

                if val:  # 命中

                    import json  # 延迟导入 JSON

                    return json.loads(val)  # 反序列化 JSON

            except Exception:

                pass  # Redis 异常时降级

        return await self._memory.get(key)  # 读取内存缓存



    # 写入缓存：同时写内存与 Redis（如可用）

    async def set(self, key: str, value: Any) -> None:

        await self._memory.set(key, value)  # 始终写入内存

        if self._redis:  # Redis 可用时同步写入

            try:

                import json  # 延迟导入 JSON

                await self._redis.setex(key, self.ttl, json.dumps(value, ensure_ascii=False))  # 带 TTL 写入

            except Exception:

                pass  # Redis 写入失败时忽略


