"""
缓存服务

提供统一的缓存访问接口，支持多种后端和高级缓存功能。
"""

from __future__ import annotations

import json
import logging
from typing import Any, Optional, Dict, List, Callable, Union, TypeVar
from functools import wraps
from datetime import timedelta

from .backend import (
    CacheBackend,
    CacheStats,
    MemoryCacheBackend,
    RedisCacheBackend,
    CacheDecorator,
)

logger = logging.getLogger(__name__)

T = TypeVar("T")


class CacheService:
    """
    缓存服务

    提供统一的缓存访问接口，支持：
    - 多后端切换（内存/Redis）
    - 命名空间隔离
    - 批量操作
    - 缓存预热
    - 统计信息
    """

    _instance: Optional["CacheService"] = None

    def __init__(
        self,
        backend: Optional[CacheBackend] = None,
        default_ttl: int = 300,
        key_prefix: str = "cfd",
    ):
        self._backend = backend or MemoryCacheBackend(default_ttl=default_ttl)
        self._default_ttl = default_ttl
        self._key_prefix = key_prefix
        self._namespaces: Dict[str, str] = {}

    @classmethod
    def create_memory(cls, max_size: int = 1000, default_ttl: int = 300) -> "CacheService":
        """创建内存缓存服务"""
        backend = MemoryCacheBackend(max_size=max_size, default_ttl=default_ttl)
        return cls(backend=backend, default_ttl=default_ttl)

    @classmethod
    def create_redis(
        cls,
        url: str = "redis://localhost:6379/0",
        default_ttl: int = 3600,
        max_connections: int = 50,
        key_prefix: str = "cfd_ai:",
    ) -> "CacheService":
        """创建 Redis 缓存服务"""
        backend = RedisCacheBackend(
            url=url,
            default_ttl=default_ttl,
            max_connections=max_connections,
            key_prefix=key_prefix,
        )
        return cls(backend=backend, default_ttl=default_ttl, key_prefix=key_prefix)

    def _make_key(self, key: str, namespace: str = "") -> str:
        """生成缓存键"""
        parts = []
        if self._key_prefix:
            parts.append(self._key_prefix)
        if namespace:
            parts.append(namespace)
        parts.append(key)
        return ":".join(parts)

    async def get(self, key: str, namespace: str = "", default: Any = None) -> Any:
        """
        获取缓存值

        Args:
            key: 缓存键
            namespace: 命名空间
            default: 默认值

        Returns:
            缓存值或默认值
        """
        cache_key = self._make_key(key, namespace)
        value = await self._backend.get(cache_key)
        return value if value is not None else default

    async def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
        namespace: str = "",
    ) -> bool:
        """
        设置缓存值

        Args:
            key: 缓存键
            value: 缓存值
            ttl: 过期时间（秒），None 使用默认值
            namespace: 命名空间

        Returns:
            是否设置成功
        """
        cache_key = self._make_key(key, namespace)
        ttl = ttl if ttl is not None else self._default_ttl
        return await self._backend.set(cache_key, value, ttl)

    async def delete(self, key: str, namespace: str = "") -> bool:
        """
        删除缓存值

        Args:
            key: 缓存键
            namespace: 命名空间

        Returns:
            是否删除成功
        """
        cache_key = self._make_key(key, namespace)
        return await self._backend.delete(cache_key)

    async def exists(self, key: str, namespace: str = "") -> bool:
        """
        检查键是否存在

        Args:
            key: 缓存键
            namespace: 命名空间

        Returns:
            是否存在
        """
        cache_key = self._make_key(key, namespace)
        return await self._backend.exists(cache_key)

    async def clear(self, namespace: str = "") -> bool:
        """
        清空缓存

        Args:
            namespace: 命名空间，为空时清空所有

        Returns:
            是否清空成功
        """
        if namespace:
            # 删除命名空间下的所有键
            pattern = self._make_key("*", namespace)
            keys = await self._backend.keys(pattern)
            for key in keys:
                await self._backend.delete(key)
            return True
        else:
            return await self._backend.clear()

    async def get_many(
        self, keys: List[str], namespace: str = ""
    ) -> Dict[str, Any]:
        """
        批量获取缓存值

        Args:
            keys: 缓存键列表
            namespace: 命名空间

        Returns:
            键值对字典
        """
        result = {}
        for key in keys:
            value = await self.get(key, namespace)
            if value is not None:
                result[key] = value
        return result

    async def set_many(
        self,
        items: Dict[str, Any],
        ttl: Optional[int] = None,
        namespace: str = "",
    ) -> bool:
        """
        批量设置缓存值

        Args:
            items: 键值对字典
            ttl: 过期时间
            namespace: 命名空间

        Returns:
            是否全部设置成功
        """
        ttl = ttl if ttl is not None else self._default_ttl
        success = True
        for key, value in items.items():
            if not await self.set(key, value, ttl, namespace):
                success = False
        return success

    async def delete_many(self, keys: List[str], namespace: str = "") -> int:
        """
        批量删除缓存值

        Args:
            keys: 缓存键列表
            namespace: 命名空间

        Returns:
            删除数量
        """
        count = 0
        for key in keys:
            if await self.delete(key, namespace):
                count += 1
        return count

    async def get_or_set(
        self,
        key: str,
        factory: Callable[[], Any],
        ttl: Optional[int] = None,
        namespace: str = "",
    ) -> Any:
        """
        获取缓存值，如果不存在则通过工厂函数创建

        Args:
            key: 缓存键
            factory: 值工厂函数
            ttl: 过期时间
            namespace: 命名空间

        Returns:
            缓存值或新创建的值
        """
        value = await self.get(key, namespace)
        if value is not None:
            return value

        # 创建新值
        if callable(factory):
            value = await factory() if hasattr(factory, "__await__") else factory()
        else:
            value = factory

        await self.set(key, value, ttl, namespace)
        return value

    async def warm_up(
        self, items: Dict[str, Any], ttl: Optional[int] = None, namespace: str = ""
    ) -> int:
        """
        缓存预热

        Args:
            items: 键值对字典
            ttl: 过期时间
            namespace: 命名空间

        Returns:
            成功预热数量
        """
        count = 0
        for key, value in items.items():
            if await self.set(key, value, ttl, namespace):
                count += 1
        return count

    def get_stats(self) -> CacheStats:
        """获取缓存统计"""
        return self._backend.get_stats()

    async def invalidate_by_pattern(self, pattern: str, namespace: str = "") -> int:
        """
        按模式使缓存失效

        Args:
            pattern: 匹配模式（支持 * 通配符）
            namespace: 命名空间

        Returns:
            失效数量
        """
        search_pattern = self._make_key(pattern, namespace)
        keys = await self._backend.keys(search_pattern)
        return await self.delete_many(keys, namespace)

    async def close(self) -> None:
        """关闭缓存服务"""
        await self._backend.close()


# 全局缓存服务实例
_cache_service: Optional[CacheService] = None


def get_cache_service() -> CacheService:
    """获取全局缓存服务"""
    global _cache_service
    if _cache_service is None:
        _cache_service = CacheService.create_memory()
    return _cache_service


def init_cache_service(backend: str = "memory", **kwargs) -> CacheService:
    """
    初始化缓存服务

    Args:
        backend: 后端类型 (memory, redis)
        **kwargs: 后端配置参数

    Returns:
        CacheService 实例
    """
    global _cache_service

    if backend == "redis":
        _cache_service = CacheService.create_redis(**kwargs)
    else:
        _cache_service = CacheService.create_memory(**kwargs)

    return _cache_service


def cached(
    key: str = "",
    ttl: int = 300,
    namespace: str = "",
    key_func: Optional[Callable] = None,
):
    """
    缓存装饰器

    Args:
        key: 缓存键模板
        ttl: 过期时间（秒）
        namespace: 命名空间
        key_func: 自定义键生成函数

    Usage:
        @cached("user:{user_id}", ttl=600)
        async def get_user(user_id: int):
            return await db.fetch_user(user_id)
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            cache = get_cache_service()

            # 生成缓存键
            if key_func:
                cache_key = key_func(func, *args, **kwargs)
            else:
                # 使用函数名和参数哈希
                import hashlib
                param_str = json.dumps([args, kwargs], sort_keys=True, default=str)
                param_hash = hashlib.md5(param_str.encode()).hexdigest()[:8]

                if key:
                    cache_key = key.format(*args, **kwargs)
                else:
                    cache_key = f"{func.__name__}:{param_hash}"

            # 尝试获取缓存
            value = await cache.get(cache_key, namespace)
            if value is not None:
                return value

            # 执行函数
            result = await func(*args, **kwargs)

            # 缓存结果
            await cache.set(cache_key, result, ttl, namespace)

            return result

        return wrapper

    return decorator


# 常用命名空间
class CacheNamespace:
    """缓存命名空间常量"""
    PROJECT = "project"
    CASE = "case"
    ARTIFACT = "artifact"
    USER = "user"
    SESSION = "session"
    OPENFOAM = "openfoam"
    MESH = "mesh"
    CAD = "cad"
    API = "api"
    QUERY = "query"


# 便捷缓存函数
async def cache_get(key: str, default: Any = None, namespace: str = "") -> Any:
    """获取缓存值"""
    cache = get_cache_service()
    return await cache.get(key, namespace, default)


async def cache_set(
    key: str, value: Any, ttl: Optional[int] = None, namespace: str = ""
) -> bool:
    """设置缓存值"""
    cache = get_cache_service()
    return await cache.set(key, value, ttl, namespace)


async def cache_delete(key: str, namespace: str = "") -> bool:
    """删除缓存值"""
    cache = get_cache_service()
    return await cache.delete(key, namespace)


async def cache_clear(namespace: str = "") -> bool:
    """清空缓存"""
    cache = get_cache_service()
    return await cache.clear(namespace)


def cache_invalidate(func: Callable, *args, **kwargs):
    """使函数缓存失效"""
    cache = get_cache_service()

    async def _invalidate():
        import hashlib
        param_str = json.dumps([args, kwargs], sort_keys=True, default=str)
        param_hash = hashlib.md5(param_str.encode()).hexdigest()[:8]
        cache_key = f"{func.__name__}:{param_hash}"
        await cache.delete(cache_key)

    return _invalidate()
