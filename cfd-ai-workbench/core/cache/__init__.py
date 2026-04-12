"""
缓存模块

提供内存和 Redis 缓存后端、缓存装饰器和缓存服务。
"""

from .backend import (
    CacheBackend,
    CacheEntry,
    CacheStats,
    MemoryCacheBackend,
    RedisCacheBackend,
    CacheDecorator,
)
from .service import CacheService, get_cache_service, cached

__all__ = [
    # Backend
    "CacheBackend",
    "CacheEntry",
    "CacheStats",
    "MemoryCacheBackend",
    "RedisCacheBackend",
    "CacheDecorator",
    # Service
    "CacheService",
    "get_cache_service",
    "cached",
]
