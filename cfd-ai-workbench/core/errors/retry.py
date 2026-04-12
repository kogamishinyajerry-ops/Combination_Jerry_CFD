"""
重试机制

提供可配置的重试策略，支持指数退避和最大重试次数。
"""

import asyncio
import logging
from typing import (
    Callable,
    Optional,
    Type,
    Tuple,
    Union,
    TypeVar,
    Any,
    List,
)
from functools import wraps
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger(__name__)


T = TypeVar("T")


class RetryStrategy(Enum):
    """重试策略"""
    FIXED = "fixed"  # 固定间隔
    EXPONENTIAL = "exponential"  # 指数退避
    LINEAR = "linear"  # 线性增长
    FIBONACCI = "fibonacci"  # 斐波那契


@dataclass
class RetryConfig:
    """重试配置"""
    max_attempts: int = 3  # 最大重试次数
    base_delay: float = 1.0  # 基础延迟（秒）
    max_delay: float = 60.0  # 最大延迟（秒）
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL  # 重试策略
    backoff_multiplier: float = 2.0  # 退避乘数
    jitter: bool = True  # 添加随机抖动
    jitter_range: float = 0.1  # 抖动范围 (10%)

    # 可重试的异常类型
    retryable_exceptions: Tuple[Type[Exception], ...] = (
        Exception,  # 默认所有异常都可重试，使用时应该覆盖
    )

    # 不可重试的异常类型（优先级高于 retryable_exceptions）
    non_retryable_exceptions: Tuple[Type[Exception], ...] = ()


@dataclass
class RetryResult:
    """重试结果"""
    success: bool
    attempts: int
    total_time: float
    last_exception: Optional[Exception] = None
    results: List[Any] = None

    def __post_init__(self):
        if self.results is None:
            self.results = []


class RetryError(Exception):
    """重试失败异常"""

    def __init__(
        self,
        message: str,
        attempts: int,
        last_exception: Optional[Exception] = None,
    ):
        self.message = message
        self.attempts = attempts
        self.last_exception = last_exception
        super().__init__(self.message)


class RetryExecutor:
    """重试执行器"""

    def __init__(self, config: Optional[RetryConfig] = None):
        self.config = config or RetryConfig()

    def calculate_delay(self, attempt: int) -> float:
        """计算延迟时间"""
        strategy = self.config.strategy
        base = self.config.base_delay
        multiplier = self.config.backoff_multiplier

        if strategy == RetryStrategy.FIXED:
            delay = base
        elif strategy == RetryStrategy.EXPONENTIAL:
            delay = base * (multiplier ** attempt)
        elif strategy == RetryStrategy.LINEAR:
            delay = base * (attempt + 1)
        elif strategy == RetryStrategy.FIBONACCI:
            delay = base * self._fibonacci(attempt + 1)
        else:
            delay = base

        # 应用最大延迟限制
        delay = min(delay, self.config.max_delay)

        # 添加抖动
        if self.config.jitter:
            import random
            jitter_amount = delay * self.config.jitter_range
            delay += random.uniform(-jitter_amount, jitter_amount)

        return max(0, delay)

    def _fibonacci(self, n: int) -> int:
        """计算斐波那契数"""
        if n <= 1:
            return n
        a, b = 0, 1
        for _ in range(n):
            a, b = b, a + b
        return a

    def is_retryable(self, exc: Exception) -> bool:
        """判断异常是否可重试"""
        # 检查不可重试异常
        if isinstance(exc, self.config.non_retryable_exceptions):
            return False

        # 检查可重试异常
        if isinstance(exc, self.config.retryable_exceptions):
            return True

        # 默认不可重试
        return False

    async def execute_async(
        self,
        func: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> RetryResult:
        """异步执行函数（带重试）"""
        start_time = datetime.utcnow()
        results = []
        last_exception = None

        for attempt in range(self.config.max_attempts):
            try:
                result = await func(*args, **kwargs)
                results.append(result)

                total_time = (datetime.utcnow() - start_time).total_seconds()
                return RetryResult(
                    success=True,
                    attempts=attempt + 1,
                    total_time=total_time,
                    results=results,
                )

            except Exception as exc:
                last_exception = exc
                results.append(exc)

                # 检查是否可重试
                if not self.is_retryable(exc):
                    logger.warning(
                        f"Non-retryable exception encountered: {type(exc).__name__}: {exc}"
                    )
                    break

                # 如果不是最后一次尝试，则等待后重试
                if attempt < self.config.max_attempts - 1:
                    delay = self.calculate_delay(attempt)
                    logger.info(
                        f"Attempt {attempt + 1} failed, retrying in {delay:.2f}s: "
                        f"{type(exc).__name__}: {exc}"
                    )
                    await asyncio.sleep(delay)

        # 所有尝试都失败
        total_time = (datetime.utcnow() - start_time).total_seconds()
        return RetryResult(
            success=False,
            attempts=self.config.max_attempts,
            total_time=total_time,
            last_exception=last_exception,
            results=results,
        )

    def execute(
        self,
        func: Callable[..., T],
        *args: Any,
        **kwargs: Any,
    ) -> RetryResult:
        """同步执行函数（带重试）"""
        start_time = datetime.utcnow()
        results = []
        last_exception = None

        for attempt in range(self.config.max_attempts):
            try:
                result = func(*args, **kwargs)
                results.append(result)

                total_time = (datetime.utcnow() - start_time).total_seconds()
                return RetryResult(
                    success=True,
                    attempts=attempt + 1,
                    total_time=total_time,
                    results=results,
                )

            except Exception as exc:
                last_exception = exc
                results.append(exc)

                # 检查是否可重试
                if not self.is_retryable(exc):
                    logger.warning(
                        f"Non-retryable exception encountered: {type(exc).__name__}: {exc}"
                    )
                    break

                # 如果不是最后一次尝试，则等待后重试
                if attempt < self.config.max_attempts - 1:
                    delay = self.calculate_delay(attempt)
                    logger.info(
                        f"Attempt {attempt + 1} failed, retrying in {delay:.2f}s: "
                        f"{type(exc).__name__}: {exc}"
                    )
                    import time
                    time.sleep(delay)

        # 所有尝试都失败
        total_time = (datetime.utcnow() - start_time).total_seconds()
        return RetryResult(
            success=False,
            attempts=self.config.max_attempts,
            total_time=total_time,
            last_exception=last_exception,
            results=results,
        )


# =============================================================================
# Decorators
# =============================================================================

def retry(
    max_attempts: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL,
    backoff_multiplier: float = 2.0,
    jitter: bool = True,
    retryable_exceptions: Tuple[Type[Exception], ...] = (Exception,),
    non_retryable_exceptions: Tuple[Type[Exception], ...] = (),
):
    """
    重试装饰器

    Args:
        max_attempts: 最大重试次数
        base_delay: 基础延迟（秒）
        max_delay: 最大延迟（秒）
        strategy: 重试策略
        backoff_multiplier: 退避乘数
        jitter: 是否添加随机抖动
        retryable_exceptions: 可重试的异常类型
        non_retryable_exceptions: 不可重试的异常类型

    Example:
        @retry(max_attempts=3, base_delay=1.0)
        async def fetch_data(url):
            ...
    """
    config = RetryConfig(
        max_attempts=max_attempts,
        base_delay=base_delay,
        max_delay=max_delay,
        strategy=strategy,
        backoff_multiplier=backoff_multiplier,
        jitter=jitter,
        retryable_exceptions=retryable_exceptions,
        non_retryable_exceptions=non_retryable_exceptions,
    )

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        executor = RetryExecutor(config)

        @wraps(func)
        async def async_wrapper(*args: Any, **kwargs: Any) -> T:
            result = await executor.execute_async(func, *args, **kwargs)
            if not result.success:
                raise RetryError(
                    f"Function {func.__name__} failed after {result.attempts} attempts",
                    attempts=result.attempts,
                    last_exception=result.last_exception,
                )
            return result.results[-1]

        @wraps(func)
        def sync_wrapper(*args: Any, **kwargs: Any) -> T:
            result = executor.execute(func, *args, **kwargs)
            if not result.success:
                raise RetryError(
                    f"Function {func.__name__} failed after {result.attempts} attempts",
                    attempts=result.attempts,
                    last_exception=result.last_exception,
                )
            return result.results[-1]

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


# =============================================================================
# Predefined Configurations
# =============================================================================

# 数据库操作重试
DATABASE_RETRY = RetryConfig(
    max_attempts=3,
    base_delay=0.5,
    max_delay=10.0,
    strategy=RetryStrategy.EXPONENTIAL,
    retryable_exceptions=(
        # OperationalError from SQLAlchemy
        Exception,  # 这里应该更具体
    ),
)

# HTTP 请求重试
HTTP_RETRY = RetryConfig(
    max_attempts=5,
    base_delay=1.0,
    max_delay=30.0,
    strategy=RetryStrategy.EXPONENTIAL,
    jitter=True,
)

# 文件操作重试
FILE_IO_RETRY = RetryConfig(
    max_attempts=3,
    base_delay=0.1,
    max_delay=1.0,
    strategy=RetryStrategy.FIXED,
    jitter=False,
)

# OpenFOAM 操作重试
OPENFOAM_RETRY = RetryConfig(
    max_attempts=2,
    base_delay=5.0,
    max_delay=30.0,
    strategy=RetryStrategy.LINEAR,
    jitter=True,
)


# =============================================================================
# Convenience Functions
# =============================================================================

async def retry_async(
    func: Callable[..., T],
    *args: Any,
    config: Optional[RetryConfig] = None,
    **kwargs: Any,
) -> T:
    """异步重试执行"""
    executor = RetryExecutor(config)
    result = await executor.execute_async(func, *args, **kwargs)
    if not result.success:
        raise RetryError(
            f"Retry failed after {result.attempts} attempts",
            attempts=result.attempts,
            last_exception=result.last_exception,
        )
    return result.results[-1]


def retry_sync(
    func: Callable[..., T],
    *args: Any,
    config: Optional[RetryConfig] = None,
    **kwargs: Any,
) -> T:
    """同步重试执行"""
    executor = RetryExecutor(config)
    result = executor.execute(func, *args, **kwargs)
    if not result.success:
        raise RetryError(
            f"Retry failed after {result.attempts} attempts",
            attempts=result.attempts,
            last_exception=result.last_exception,
        )
    return result.results[-1]
