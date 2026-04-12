"""
缓存后端抽象

定义缓存接口和实现（内存、Redis）。
"""

from __future__ import annotations

import json
import logging
import pickle
import hashlib
import time
from abc import ABC, abstractmethod
from typing import Any, Optional, Dict, List, Tuple, Callable, Union
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from functools import wraps
from collections import OrderedDict

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    """缓存条目"""
    key: str
    value: Any
    ttl: int = 0  # 0 表示永不过期
    created_at: float = field(default_factory=time.time)
    hits: int = 0
    misses: int = 0

    @property
    def is_expired(self) -> bool:
        """检查是否过期"""
        if self.ttl <= 0:
            return False
        return time.time() - self.created_at > self.ttl

    @property
    def age(self) -> float:
        """获取缓存年龄（秒）"""
        return time.time() - self.created_at

    def touch(self) -> None:
        """更新访问时间"""
        self.hits += 1


@dataclass
class CacheStats:
    """缓存统计"""
    hits: int = 0
    misses: int = 0
    sets: int = 0
    deletes: int = 0
    evictions: int = 0
    size: int = 0
    max_size: int = 0

    @property
    def hit_rate(self) -> float:
        """缓存命中率"""
        total = self.hits + self.misses
        return self.hits / total if total > 0 else 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "hits": self.hits,
            "misses": self.misses,
            "sets": self.sets,
            "deletes": self.deletes,
            "evictions": self.evictions,
            "size": self.size,
            "max_size": self.max_size,
            "hit_rate": f"{self.hit_rate:.2%}",
        }


class CacheBackend(ABC):
    """缓存后端抽象接口"""

    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        pass

    @abstractmethod
    async def set(self, key: str, value: Any, ttl: int = 0) -> bool:
        """设置缓存值"""
        pass

    @abstractmethod
    async def delete(self, key: str) -> bool:
        """删除缓存值"""
        pass

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """检查键是否存在"""
        pass

    @abstractmethod
    async def clear(self) -> bool:
        """清空缓存"""
        pass

    @abstractmethod
    async def keys(self, pattern: str = "*") -> List[str]:
        """获取匹配的键"""
        pass

    @abstractmethod
    def get_stats(self) -> CacheStats:
        """获取缓存统计"""
        pass

    @abstractmethod
    async def close(self) -> None:
        """关闭缓存连接"""
        pass


class MemoryCacheBackend(CacheBackend):
    """
    内存缓存后端

    使用 LRU 淘汰策略的内存缓存实现。
    """

    def __init__(self, max_size: int = 1000, default_ttl: int = 300):
        self._cache: OrderedDict[str, CacheEntry] = OrderedDict()
        self._max_size = max_size
        self._default_ttl = default_ttl
        self._stats = CacheStats(max_size=max_size)
        self._lock = None

    async def _ensure_lock(self):
        """确保异步锁存在"""
        if self._lock is None:
            import asyncio
            self._lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        await self._ensure_lock()

        async with self._lock:
            if key not in self._cache:
                self._stats.misses += 1
                return None

            entry = self._cache[key]

            # 检查过期
            if entry.is_expired:
                del self._cache[key]
                self._stats.misses += 1
                self._stats.evictions += 1
                self._stats.size = len(self._cache)
                return None

            # 更新 LRU 顺序
            self._cache.move_to_end(key)
            entry.touch()
            self._stats.hits += 1

            return entry.value

    async def set(self, key: str, value: Any, ttl: int = 0) -> bool:
        """设置缓存值"""
        await self._ensure_lock()

        async with self._lock:
            # 使用默认 TTL
            if ttl == 0:
                ttl = self._default_ttl

            # 检查容量
            if key not in self._cache and len(self._cache) >= self._max_size:
                # LRU 淘汰
                oldest_key = next(iter(self._cache))
                del self._cache[oldest_key]
                self._stats.evictions += 1

            self._cache[key] = CacheEntry(key=key, value=value, ttl=ttl)
            self._cache.move_to_end(key)
            self._stats.sets += 1
            self._stats.size = len(self._cache)

            return True

    async def delete(self, key: str) -> bool:
        """删除缓存值"""
        await self._ensure_lock()

        async with self._lock:
            if key in self._cache:
                del self._cache[key]
                self._stats.deletes += 1
                self._stats.size = len(self._cache)
                return True
            return False

    async def exists(self, key: str) -> bool:
        """检查键是否存在"""
        await self._ensure_lock()

        async with self._lock:
            if key not in self._cache:
                return False

            # 检查过期
            if self._cache[key].is_expired:
                del self._cache[key]
                self._stats.size = len(self._cache)
                return False

            return True

    async def clear(self) -> bool:
        """清空缓存"""
        await self._ensure_lock()

        async with self._lock:
            self._cache.clear()
            self._stats.size = 0
            return True

    async def keys(self, pattern: str = "*") -> List[str]:
        """获取匹配的键"""
        await self._ensure_lock()

        import fnmatch

        async with self._lock:
            if pattern == "*":
                return list(self._cache.keys())

            return [
                k for k in self._cache.keys()
                if fnmatch.fnmatch(k, pattern) and not self._cache[k].is_expired
            ]

    def get_stats(self) -> CacheStats:
        """获取缓存统计"""
        self._stats.size = len(self._cache)
        return self._stats

    async def close(self) -> None:
        """关闭缓存"""
        await self._ensure_lock()

        async with self._lock:
            self._cache.clear()


class RedisCacheBackend(CacheBackend):
    """
    Redis 缓存后端

    使用 Redis 作为分布式缓存后端。
    """

    def __init__(
        self,
        url: str = "redis://localhost:6379/0",
        default_ttl: int = 3600,
        max_connections: int = 50,
        key_prefix: str = "cfd_ai:",
    ):
        self._url = url
        self._default_ttl = default_ttl
        self._max_connections = max_connections
        self._key_prefix = key_prefix
        self._stats = CacheStats()
        self._pool = None
        self._client = None

    def _get_key(self, key: str) -> str:
        """获取带前缀的键"""
        return f"{self._key_prefix}{key}"

    async def _ensure_client(self):
        """确保 Redis 客户端已连接"""
        if self._client is None:
            try:
                import aioredis
                self._pool = await aioredis.from_url(
                    self._url,
                    max_connections=self._max_connections,
                )
                self._client = self._pool
            except ImportError:
                raise ImportError(
                    "aioredis or redis package required for Redis cache. "
                    "Install with: pip install 'redis[hiredis]'"
                )

    async def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        await self._ensure_client()

        try:
            redis_key = self._get_key(key)
            value = await self._client.get(redis_key)

            if value is None:
                self._stats.misses += 1
                return None

            self._stats.hits += 1

            # 尝试解析 JSON
            try:
                return json.loads(value)
            except (json.JSONDecodeError, TypeError):
                # 返回原始字节
                return value

        except Exception as e:
            logger.error(f"Redis get error: {e}")
            self._stats.misses += 1
            return None

    async def set(self, key: str, value: Any, ttl: int = 0) -> bool:
        """设置缓存值"""
        await self._ensure_client()

        try:
            redis_key = self._get_key(key)

            # 序列化值
            if isinstance(value, (str, int, float, bool)):
                serialized = str(value)
            else:
                try:
                    serialized = json.dumps(value)
                except (TypeError, ValueError):
                    serialized = str(value)

            # 设置 TTL
            if ttl == 0:
                ttl = self._default_ttl

            if ttl > 0:
                await self._client.setex(redis_key, ttl, serialized)
            else:
                await self._client.set(redis_key, serialized)

            self._stats.sets += 1
            return True

        except Exception as e:
            logger.error(f"Redis set error: {e}")
            return False

    async def delete(self, key: str) -> bool:
        """删除缓存值"""
        await self._ensure_client()

        try:
            redis_key = self._get_key(key)
            result = await self._client.delete(redis_key)

            if result > 0:
                self._stats.deletes += 1
                return True
            return False

        except Exception as e:
            logger.error(f"Redis delete error: {e}")
            return False

    async def exists(self, key: str) -> bool:
        """检查键是否存在"""
        await self._ensure_client()

        try:
            redis_key = self._get_key(key)
            result = await self._client.exists(redis_key)
            return result > 0

        except Exception as e:
            logger.error(f"Redis exists error: {e}")
            return False

    async def clear(self) -> bool:
        """清空缓存（只删除带前缀的键）"""
        await self._ensure_client()

        try:
            pattern = self._get_key("*")
            keys = []

            async for key in self._client.scan_iter(match=pattern):
                keys.append(key)

            if keys:
                await self._client.delete(*keys)

            return True

        except Exception as e:
            logger.error(f"Redis clear error: {e}")
            return False

    async def keys(self, pattern: str = "*") -> List[str]:
        """获取匹配的键"""
        await self._ensure_client()

        try:
            redis_pattern = self._get_key(pattern)
            keys = []

            async for key in self._client.scan_iter(match=redis_pattern):
                # 移除前缀
                keys.append(key.decode().replace(self._key_prefix, "", 1))

            return keys

        except Exception as e:
            logger.error(f"Redis keys error: {e}")
            return []

    def get_stats(self) -> CacheStats:
        """获取缓存统计"""
        # Redis 需要通过 INFO 命令获取统计
        # 这里返回本地统计
        return self._stats

    async def close(self) -> None:
        """关闭 Redis 连接"""
        if self._pool:
            await self._pool.close()
            self._pool = None
            self._client = None


class CacheDecorator:
    """缓存装饰器"""

    def __init__(
        self,
        backend: CacheBackend,
        key_prefix: str = "",
        key_func: Optional[Callable] = None,
        ttl: int = 0,
    ):
        self._backend = backend
        self._key_prefix = key_prefix
        self._key_func = key_func
        self._ttl = ttl

    def _make_key(self, func: Callable, *args, **kwargs) -> str:
        """生成缓存键"""
        if self._key_func:
            return self._key_func(func, *args, **kwargs)

        # 默认键生成策略
        parts = [self._key_prefix, func.__name__]

        # 添加参数哈希
        if args or kwargs:
            param_str = json.dumps([args, kwargs], sort_keys=True, default=str)
            param_hash = hashlib.md5(param_str.encode()).hexdigest()[:8]
            parts.append(param_hash)

        return ":".join(filter(None, parts))

    def __call__(self, func: Callable) -> Callable:
        """装饰异步函数"""

        @wraps(func)
        async def wrapper(*args, **kwargs):
            key = self._make_key(func, *args, **kwargs)

            # 尝试从缓存获取
            cached_value = await self._backend.get(key)
            if cached_value is not None:
                return cached_value

            # 执行函数
            result = await func(*args, **kwargs)

            # 缓存结果
            await self._backend.set(key, result, self._ttl)

            return result

        return wrapper

    def invalidate(self, func: Callable, *args, **kwargs):
        """使缓存失效"""

        async def _invalidate():
            key = self._make_key(func, *args, **kwargs)
            await self._backend.delete(key)

        return _invalidate()
