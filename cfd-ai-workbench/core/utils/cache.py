"""
Redis Cache System for CFD Workbench

Provides caching for:
- CFD simulation results
- Mesh quality data
- Case metadata
- API responses
"""

import json
import hashlib
from typing import Any, Optional, Callable
from functools import wraps
from datetime import timedelta

import redis

from configs.settings import get_settings


class CacheManager:
    """
    Redis cache manager for CFD Workbench.

    Supports:
    - Key-value caching with TTL
    - JSON serialization/deserialization
    - Cache invalidation patterns
    - Automatic key prefixing
    """

    # Cache key prefixes
    PREFIX_CASE = "case:"
    PREFIX_MESH = "mesh:"
    PREFIX_RESULT = "result:"
    PREFIX_API = "api:"
    PREFIX_ARTIFACT = "artifact:"

    # Default TTLs
    DEFAULT_TTL = 3600  # 1 hour
    SHORT_TTL = 300  # 5 minutes
    LONG_TTL = 86400  # 24 hours

    def __init__(
        self,
        redis_url: Optional[str] = None,
        key_prefix: str = "cfd:",
    ):
        """
        Initialize cache manager.

        Args:
            redis_url: Redis connection URL
            key_prefix: Prefix for all cache keys
        """
        settings = get_settings()
        self.redis_url = redis_url or settings.redis_url
        self.key_prefix = key_prefix
        self._client: Optional[redis.Redis] = None

    @property
    def client(self) -> redis.Redis:
        """Get or create Redis client."""
        if self._client is None:
            self._client = redis.from_url(
                self.redis_url,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
        return self._client

    def _make_key(self, prefix: str, *parts: str) -> str:
        """Create a cache key with prefix."""
        key_parts = [self.key_prefix, prefix] + list(parts)
        return ":".join(key_parts)

    def get(self, key: str) -> Optional[Any]:
        """
        Get value from cache.

        Args:
            key: Cache key

        Returns:
            Cached value or None
        """
        try:
            value = self.client.get(key)
            if value is None:
                return None
            return json.loads(value)
        except (redis.RedisError, json.JSONDecodeError):
            return None

    def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
    ) -> bool:
        """
        Set value in cache.

        Args:
            key: Cache key
            value: Value to cache (will be JSON serialized)
            ttl: Time to live in seconds

        Returns:
            True if successful
        """
        try:
            serialized = json.dumps(value)
            if ttl:
                return bool(self.client.setex(key, ttl, serialized))
            else:
                return bool(self.client.set(key, serialized))
        except (redis.RedisError, TypeError):
            return False

    def delete(self, key: str) -> bool:
        """Delete key from cache."""
        try:
            return bool(self.client.delete(key))
        except redis.RedisError:
            return False

    def exists(self, key: str) -> bool:
        """Check if key exists."""
        try:
            return bool(self.client.exists(key))
        except redis.RedisError:
            return False

    def expire(self, key: str, ttl: int) -> bool:
        """Set expiration on key."""
        try:
            return bool(self.client.expire(key, ttl))
        except redis.RedisError:
            return False

    def ttl(self, key: str) -> int:
        """Get remaining TTL for key."""
        try:
            return self.client.ttl(key)
        except redis.RedisError:
            return -1

    # Convenience methods for CFD data

    def get_case(self, case_id: int) -> Optional[dict]:
        """Get case metadata from cache."""
        return self.get(self._make_key(self.PREFIX_CASE, str(case_id)))

    def set_case(self, case_id: int, case_data: dict, ttl: int = DEFAULT_TTL) -> bool:
        """Cache case metadata."""
        return self.set(self._make_key(self.PREFIX_CASE, str(case_id)), case_data, ttl)

    def delete_case(self, case_id: int) -> bool:
        """Delete case from cache."""
        return self.delete(self._make_key(self.PREFIX_CASE, str(case_id)))

    def get_mesh_quality(self, case_id: int) -> Optional[dict]:
        """Get mesh quality data from cache."""
        return self.get(self._make_key(self.PREFIX_MESH, str(case_id), "quality"))

    def set_mesh_quality(
        self,
        case_id: int,
        quality_data: dict,
        ttl: int = LONG_TTL,
    ) -> bool:
        """Cache mesh quality data."""
        return self.set(
            self._make_key(self.PREFIX_MESH, str(case_id), "quality"),
            quality_data,
            ttl,
        )

    def get_solver_result(self, case_id: int, solver: str) -> Optional[dict]:
        """Get solver results from cache."""
        return self.get(
            self._make_key(self.PREFIX_RESULT, str(case_id), solver)
        )

    def set_solver_result(
        self,
        case_id: int,
        solver: str,
        result_data: dict,
        ttl: int = LONG_TTL,
    ) -> bool:
        """Cache solver results."""
        return self.set(
            self._make_key(self.PREFIX_RESULT, str(case_id), solver),
            result_data,
            ttl,
        )

    def get_api_response(self, endpoint: str, params_hash: str) -> Optional[dict]:
        """Get cached API response."""
        return self.get(self._make_key(self.PREFIX_API, endpoint, params_hash))

    def set_api_response(
        self,
        endpoint: str,
        params_hash: str,
        response_data: dict,
        ttl: int = SHORT_TTL,
    ) -> bool:
        """Cache API response."""
        return self.set(
            self._make_key(self.PREFIX_API, endpoint, params_hash),
            response_data,
            ttl,
        )

    # Cache invalidation

    def invalidate_case(self, case_id: int) -> None:
        """Invalidate all cache entries for a case."""
        pattern = self._make_key(self.PREFIX_CASE, str(case_id), "*")
        self._delete_pattern(pattern)

        pattern = self._make_key(self.PREFIX_MESH, str(case_id), "*")
        self._delete_pattern(pattern)

        pattern = self._make_key(self.PREFIX_RESULT, str(case_id), "*")
        self._delete_pattern(pattern)

    def _delete_pattern(self, pattern: str) -> None:
        """Delete all keys matching pattern."""
        try:
            keys = self.client.keys(pattern)
            if keys:
                self.client.delete(*keys)
        except redis.RedisError:
            pass

    # Health check

    def health_check(self) -> dict:
        """Check Redis connectivity."""
        try:
            self.client.ping()
            info = self.client.info("memory")
            return {
                "status": "healthy",
                "connected": True,
                "used_memory": info.get("used_memory_human", "unknown"),
            }
        except redis.RedisError as e:
            return {
                "status": "unhealthy",
                "connected": False,
                "error": str(e),
            }

    def close(self) -> None:
        """Close Redis connection."""
        if self._client:
            self._client.close()
            self._client = None


def make_cache_key(*parts: str) -> str:
    """
    Create a hash key from parts.

    Useful for creating cache keys from complex parameters.
    """
    combined = "|".join(str(p) for p in parts)
    return hashlib.md5(combined.encode()).hexdigest()


def cached(
    ttl: int = 3600,
    key_prefix: str = "",
):
    """
    Decorator for caching function results.

    Args:
        ttl: Time to live in seconds
        key_prefix: Prefix for cache key

    Example:
        @cached(ttl=300, key_prefix="api")
        def get_case_data(case_id: int):
            return api.call(case_id)
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Build cache key from function name and args
            key_parts = [key_prefix, func.__name__] + [str(a) for a in args]
            cache_key = ":".join(key_parts)

            # Try to get from cache
            cache = _global_cache
            cached_value = cache.get(cache_key)
            if cached_value is not None:
                return cached_value

            # Call function and cache result
            result = func(*args, **kwargs)
            cache.set(cache_key, result, ttl)
            return result

        return wrapper
    return decorator


# Global cache instance
_global_cache: Optional[CacheManager] = None


def get_cache() -> CacheManager:
    """Get global cache manager instance."""
    global _global_cache
    if _global_cache is None:
        _global_cache = CacheManager()
    return _global_cache


def configure_cache(redis_url: str) -> CacheManager:
    """Configure global cache with Redis URL."""
    global _global_cache
    _global_cache = CacheManager(redis_url=redis_url)
    return _global_cache
