"""
CAD 缓存模块

提供多层缓存系统用于优化 CAD 处理性能。
"""

from .manager import (
    # 缓存层级
    CacheLevel,
    # 缓存统计
    CacheLayerStats,
    CADCacheStats,
    # 缓存实现
    InMemoryCache,
    RedisCache,
    DiskCache,
    # 缓存管理器
    CADCacheManager,
    # 缓存键生成器
    CacheKeyGenerator,
    # 缓存装饰器
    cad_cache,
    # 全局实例
    get_cad_cache_manager,
)

__all__ = [
    # 缓存层级
    "CacheLevel",
    # 缓存统计
    "CacheLayerStats",
    "CADCacheStats",
    # 缓存实现
    "InMemoryCache",
    "RedisCache",
    "DiskCache",
    # 缓存管理器
    "CADCacheManager",
    # 缓存键生成器
    "CacheKeyGenerator",
    # 缓存装饰器
    "cad_cache",
    # 全局实例
    "get_cad_cache_manager",
]
