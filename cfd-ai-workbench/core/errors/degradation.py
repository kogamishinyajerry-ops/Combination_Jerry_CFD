"""
优雅降级和熔断器

当服务不可用时提供降级方案，防止雪崩效应。
"""

import asyncio
import logging
from typing import Any, Callable, Optional, TypeVar, Dict, List
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from enum import Enum
from functools import wraps
import threading

logger = logging.getLogger(__name__)

T = TypeVar("T")


class CircuitState(Enum):
    """熔断器状态"""
    CLOSED = "closed"  # 正常状态，请求正常通过
    OPEN = "open"  # 熔断状态，请求直接失败
    HALF_OPEN = "half_open"  # 半开状态，允许少量请求通过


@dataclass
class CircuitBreakerConfig:
    """熔断器配置"""
    failure_threshold: int = 5  # 失败阈值
    success_threshold: int = 2  # 成功阈值（用于半开状态恢复）
    timeout: float = 60.0  # 熔断超时（秒）
    rolling_window: float = 10.0  # 滚动窗口（秒）
    min_requests: int = 10  # 最小请求数


@dataclass
class RequestResult:
    """请求结果记录"""
    success: bool
    timestamp: datetime
    latency: float


class CircuitBreaker:
    """
    熔断器

    当失败率达到阈值时，熔断器打开，直接拒绝请求。
    一段时间后进入半开状态，尝试恢复。
    """

    def __init__(
        self,
        name: str,
        config: Optional[CircuitBreakerConfig] = None,
    ):
        self.name = name
        self.config = config or CircuitBreakerConfig()
        self._state = CircuitState.CLOSED
        self._opened_at: Optional[datetime] = None
        self._results: List[RequestResult] = []
        self._lock = threading.Lock()

    @property
    def state(self) -> CircuitState:
        """获取当前状态"""
        with self._lock:
            # 检查是否应该从 OPEN 转换到 HALF_OPEN
            if self._state == CircuitState.OPEN:
                if self._opened_at and datetime.utcnow() >= self._opened_at + timedelta(seconds=self.config.timeout):
                    logger.info(f"Circuit breaker '{self.name}' transitioning to HALF_OPEN")
                    self._state = CircuitState.HALF_OPEN

            return self._state

    def _clean_old_results(self):
        """清理过期的结果记录"""
        cutoff = datetime.utcnow() - timedelta(seconds=self.config.rolling_window)
        self._results = [r for r in self._results if r.timestamp > cutoff]

    def _get_failure_rate(self) -> float:
        """计算失败率"""
        if not self._results:
            return 0.0

        failures = sum(1 for r in self._results if not r.success)
        return failures / len(self._results)

    def _get_success_count(self) -> int:
        """获取最近的成功次数"""
        return sum(1 for r in self._results if r.success)

    def record_success(self, latency: float = 0.0):
        """记录成功"""
        with self._lock:
            self._results.append(RequestResult(
                success=True,
                timestamp=datetime.utcnow(),
                latency=latency,
            ))
            self._clean_old_results()

            # 半开状态下，成功数达到阈值则关闭熔断器
            if self._state == CircuitState.HALF_OPEN:
                if self._get_success_count() >= self.config.success_threshold:
                    logger.info(f"Circuit breaker '{self.name}' transitioning to CLOSED")
                    self._state = CircuitState.CLOSED
                    self._results.clear()

    def record_failure(self):
        """记录失败"""
        with self._lock:
            self._results.append(RequestResult(
                success=False,
                timestamp=datetime.utcnow(),
                latency=0.0,
            ))
            self._clean_old_results()

            # 检查是否应该打开熔断器
            if len(self._results) >= self.config.min_requests:
                if self._get_failure_rate() >= self.config.failure_threshold / 100:
                    if self._state != CircuitState.OPEN:
                        logger.warning(
                            f"Circuit breaker '{self.name}' opening due to "
                            f"{self._get_failure_rate():.1%} failure rate"
                        )
                        self._state = CircuitState.OPEN
                        self._opened_at = datetime.utcnow()

    def can_attempt(self) -> bool:
        """是否可以尝试请求"""
        state = self.state
        if state == CircuitState.OPEN:
            return False
        return True

    async def call(
        self,
        func: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        """通过熔断器调用函数"""
        if not self.can_attempt():
            raise CircuitBreakerOpenError(
                f"Circuit breaker '{self.name}' is OPEN"
            )

        start_time = datetime.utcnow()
        try:
            result = await func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs)
            latency = (datetime.utcnow() - start_time).total_seconds()
            self.record_success(latency)
            return result
        except Exception as exc:
            self.record_failure()
            raise


class CircuitBreakerOpenError(Exception):
    """熔断器打开异常"""
    pass


# =============================================================================
# Fallback Functions
# =============================================================================

class FallbackRegistry:
    """降级函数注册表"""

    def __init__(self):
        self._fallbacks: Dict[str, Callable] = {}

    def register(self, name: str, func: Callable) -> None:
        """注册降级函数"""
        self._fallbacks[name] = func
        logger.info(f"Registered fallback: {name}")

    def get(self, name: str) -> Optional[Callable]:
        """获取降级函数"""
        return self._fallbacks.get(name)

    def has(self, name: str) -> bool:
        """检查是否有降级函数"""
        return name in self._fallbacks


# 全局降级函数注册表
_fallback_registry = FallbackRegistry()


def get_fallback_registry() -> FallbackRegistry:
    """获取全局降级函数注册表"""
    return _fallback_registry


# =============================================================================
# Decorators
# =============================================================================

def circuit_breaker(
    name: str,
    failure_threshold: int = 5,
    success_threshold: int = 2,
    timeout: float = 60.0,
    rolling_window: float = 10.0,
    min_requests: int = 10,
):
    """
    熔断器装饰器

    Args:
        name: 熔断器名称
        failure_threshold: 失败阈值（次数或百分比）
        success_threshold: 成功阈值
        timeout: 熔断超时（秒）
        rolling_window: 滚动窗口（秒）
        min_requests: 最小请求数

    Example:
        @circuit_breaker("database", failure_threshold=5, timeout=30)
        async def query_database():
            ...
    """
    config = CircuitBreakerConfig(
        failure_threshold=failure_threshold,
        success_threshold=success_threshold,
        timeout=timeout,
        rolling_window=rolling_window,
        min_requests=min_requests,
    )

    breaker = CircuitBreaker(name, config)

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> T:
            return await breaker.call(func, *args, **kwargs)

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> T:
            if not breaker.can_attempt():
                raise CircuitBreakerOpenError(
                    f"Circuit breaker '{name}' is OPEN"
                )

            try:
                result = func(*args, **kwargs)
                breaker.record_success()
                return result
            except Exception:
                breaker.record_failure()
                raise

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


def fallback(
    fallback_func: Optional[Callable] = None,
    name: Optional[str] = None,
):
    """
    降级装饰器

    当函数抛出异常时，使用降级函数返回默认值。

    Args:
        fallback_func: 降级函数
        name: 降级函数名称（用于从注册表查找）

    Example:
        @fallback(lambda: {"data": []})
        async def fetch_data():
            ...

        # 或使用注册表
        @fallback(name="default_data")
        async def fetch_data():
            ...
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> T:
            try:
                return await func(*args, **kwargs)
            except Exception as exc:
                # 获取降级函数
                fb = fallback_func
                if fb is None and name:
                    fb = _fallback_registry.get(name)

                if fb is not None:
                    logger.warning(
                        f"Using fallback for {func.__name__}: {exc}"
                    )
                    if asyncio.iscoroutinefunction(fb):
                        return await fb()
                    else:
                        return fb()
                raise

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> T:
            try:
                return func(*args, **kwargs)
            except Exception as exc:
                fb = fallback_func
                if fb is None and name:
                    fb = _fallback_registry.get(name)

                if fb is not None:
                    logger.warning(
                        f"Using fallback for {func.__name__}: {exc}"
                    )
                    return fb()
                raise

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


# =============================================================================
# Predefined Fallbacks
# =============================================================================

def register_default_fallbacks():
    """注册默认降级函数"""

    # 空列表降级
    async def empty_list_fallback():
        return []

    _fallback_registry.register("empty_list", empty_list_fallback)

    # 空字典降级
    async def empty_dict_fallback():
        return {}

    _fallback_registry.register("empty_dict", empty_dict_fallback)

    # 默认错误响应
    async def error_response_fallback():
        return {
            "error": "Service temporarily unavailable",
            "code": "SERVICE_UNAVAILABLE",
        }

    _fallback_registry.register("error_response", error_response_fallback)

    # 缓存降级
    async def cache_disabled_fallback():
        return None

    _fallback_registry.register("cache_disabled", cache_disabled_fallback)

    logger.info("Registered default fallback functions")


# 自动注册默认降级函数
register_default_fallbacks()
