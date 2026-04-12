"""
CAD 错误恢复机制

实现多级错误恢复策略，提高 CAD 处理的鲁棒性。
"""

import logging
from typing import Any, Dict, List, Optional, Callable, Tuple
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod
import time

from .exceptions import (
    CADProcessingError,
    CADSeverity,
    FileFormatError,
    GeometryCorruptionError,
    TopologyError,
)

logger = logging.getLogger(__name__)


class RecoveryStrategy(Enum):
    """恢复策略"""
    RETRY = "retry"  # 重试
    PARAMETER_ADJUSTMENT = "parameter_adjustment"  # 参数调整
    DEGRADATION = "degradation"  # 降级处理
    FALLBACK = "fallback"  # 备用方案
    SKIP = "skip"  # 跳过
    FAIL = "fail"  # 失败


@dataclass
class RecoveryAction:
    """恢复动作"""
    strategy: RecoveryStrategy
    description: str
    max_attempts: int = 3
    action_func: Optional[Callable] = None
    params: Dict[str, Any] = field(default_factory=dict)

    # 执行结果
    attempted: int = 0
    succeeded: bool = False
    error_message: Optional[str] = None


@dataclass
class RecoveryResult:
    """恢复结果"""
    strategy_used: Optional[RecoveryStrategy] = None
    success: bool = False
    attempts_made: int = 0
    recovered_value: Optional[Any] = None
    remaining_error: Optional[Exception] = None
    fallback_used: bool = False
    recovery_time: float = 0.0


class RecoveryLevel(Enum):
    """恢复级别"""
    L1_PARAMETER_RETRY = "l1"  # 参数重试
    L2_DEGRADATION = "l2"  # 降级处理
    L3_FALLBACK = "l3"  # 备用方案


class CADRecoveryManager:
    """
    CAD 恢复管理器

    管理错误恢复策略和执行恢复动作。
    """

    def __init__(self):
        self._recovery_chains: Dict[type, List[RecoveryAction]] = {}
        self._fallback_values: Dict[str, Any] = {}
        self._cache: Dict[str, Any] = {}

        # 注册默认恢复链
        self._register_default_recovery_chains()

    def _register_default_recovery_chains(self):
        """注册默认恢复链"""
        # 文件格式错误的恢复链
        self._recovery_chains[FileFormatError] = [
            RecoveryAction(
                strategy=RecoveryStrategy.RETRY,
                description="使用备用格式加载器",
                max_attempts=2,
                params={"try_alternate_parsers": True},
            ),
            RecoveryAction(
                strategy=RecoveryStrategy.DEGRADATION,
                description="降级为部分加载",
                max_attempts=1,
                params={"load_partial": True},
            ),
        ]

        # 几何损坏错误的恢复链
        self._recovery_chains[GeometryCorruptionError] = [
            RecoveryAction(
                strategy=RecoveryStrategy.PARAMETER_ADJUSTMENT,
                description="调整容差并重试",
                max_attempts=3,
                params={"tolerance_factors": [1.1, 2.0, 5.0]},
            ),
            RecoveryAction(
                strategy=RecoveryStrategy.RETRY,
                description="使用几何修复工具",
                max_attempts=1,
                params={"run_healer": True},
            ),
            RecoveryAction(
                strategy=RecoveryStrategy.DEGRADATION,
                description="简化几何",
                max_attempts=1,
                params={"simplify": True},
            ),
        ]

        # 拓扑错误的恢复链
        self._recovery_chains[TopologyError] = [
            RecoveryAction(
                strategy=RecoveryStrategy.PARAMETER_ADJUSTMENT,
                description="调整缝合容差",
                max_attempts=3,
                params={"sewing_tolerances": [0.001, 0.01, 0.1]},
            ),
            RecoveryAction(
                strategy=RecoveryStrategy.RETRY,
                description="执行拓扑缝合",
                max_attempts=1,
                params={"sew_faces": True},
            ),
        ]

    def recover(
        self,
        error: Exception,
        operation: Callable,
        context: Optional[Dict[str, Any]] = None,
    ) -> RecoveryResult:
        """
        执行错误恢复

        Args:
            error: 发生的错误
            operation: 需要恢复的操作
            context: 上下文信息

        Returns:
            恢复结果
        """
        start_time = time.time()
        result = RecoveryResult()

        # 确定错误类型
        error_type = type(error)

        # 获取恢复链
        recovery_chain = self._get_recovery_chain(error_type, error)

        if not recovery_chain:
            result.remaining_error = error
            return result

        # 尝试每个恢复动作
        for action in recovery_chain:
            result.attempts_made += 1
            action.attempted += 1

            try:
                # 执行恢复动作
                recovered_value = self._execute_recovery_action(
                    action, operation, error, context
                )

                result.strategy_used = action.strategy
                result.success = True
                result.recovered_value = recovered_value
                action.succeeded = True

                logger.info(
                    f"Recovery succeeded using {action.strategy.value}: "
                    f"{action.description}"
                )
                break

            except Exception as e:
                action.error_message = str(e)
                logger.warning(
                    f"Recovery attempt failed ({action.strategy.value}): {e}"
                )

                # 如果是最后一次尝试，记录错误
                if action.attempted >= action.max_attempts:
                    result.remaining_error = e

        result.recovery_time = time.time() - start_time
        return result

    def _get_recovery_chain(
        self,
        error_type: type,
        error: Exception,
    ) -> Optional[List[RecoveryAction]]:
        """获取恢复链"""
        # 查找直接匹配
        if error_type in self._recovery_chains:
            return self._recovery_chains[error_type]

        # 查找基类匹配
        for registered_type, chain in self._recovery_chains.items():
            if isinstance(error, registered_type):
                return chain

        return None

    def _execute_recovery_action(
        self,
        action: RecoveryAction,
        operation: Callable,
        original_error: Exception,
        context: Optional[Dict[str, Any]],
    ) -> Any:
        """执行恢复动作"""
        # 根据策略执行不同的恢复逻辑
        if action.strategy == RecoveryStrategy.RETRY:
            return self._retry_with_params(
                operation, action.params, context
            )

        elif action.strategy == RecoveryStrategy.PARAMETER_ADJUSTMENT:
            return self._adjust_parameters_and_retry(
                operation, action.params, context
            )

        elif action.strategy == RecoveryStrategy.DEGRADATION:
            return self._degrade_and_retry(
                operation, action.params, context
            )

        elif action.strategy == RecoveryStrategy.FALLBACK:
            return self._use_fallback(
                operation, action.params, context
            )

        elif action.strategy == RecoveryStrategy.SKIP:
            return None  # 跳过操作

        else:
            raise original_error

    def _retry_with_params(
        self,
        operation: Callable,
        params: Dict[str, Any],
        context: Optional[Dict[str, Any]],
    ) -> Any:
        """使用参数重试"""
        updated_context = {**(context or {}), **params}
        return operation(**updated_context)

    def _adjust_parameters_and_retry(
        self,
        operation: Callable,
        params: Dict[str, Any],
        context: Optional[Dict[str, Any]],
    ) -> Any:
        """调整参数并重试"""
        updated_context = {**(context or {}), **params}
        return operation(**updated_context)

    def _degrade_and_retry(
        self,
        operation: Callable,
        params: Dict[str, Any],
        context: Optional[Dict[str, Any]],
    ) -> Any:
        """降级并重试"""
        # 启用降级模式
        updated_context = {
            **(context or {}),
            "degraded_mode": True,
            **params
        }
        return operation(**updated_context)

    def _use_fallback(
        self,
        operation: Callable,
        params: Dict[str, Any],
        context: Optional[Dict[str, Any]],
    ) -> Any:
        """使用备用方案"""
        # 查找缓存的结果
        cache_key = params.get("cache_key")
        if cache_key and cache_key in self._cache:
            logger.info(f"Using cached fallback for {cache_key}")
            return self._cache[cache_key]

        # 使用默认值
        fallback_key = params.get("fallback_key")
        if fallback_key and fallback_key in self._fallback_values:
            return self._fallback_values[fallback_key]

        raise ValueError("No fallback available")

    def register_fallback(self, key: str, value: Any):
        """注册备用值"""
        self._fallback_values[key] = value
        logger.info(f"Registered fallback: {key}")

    def cache_result(self, key: str, value: Any):
        """缓存结果"""
        self._cache[key] = value

    def clear_cache(self):
        """清空缓存"""
        self._cache.clear()


class TolerantCADProcessor:
    """
    容错 CAD 处理器

    使用恢复管理器实现容错处理。
    """

    def __init__(
        self,
        recovery_manager: Optional[CADRecoveryManager] = None,
        max_recovery_attempts: int = 3,
    ):
        self.recovery_manager = recovery_manager or CADRecoveryManager()
        self.max_recovery_attempts = max_recovery_attempts

    def process_with_recovery(
        self,
        operation: Callable,
        operation_name: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[bool, Any, Optional[RecoveryResult]]:
        """
        带恢复处理执行操作

        Args:
            operation: 要执行的操作
            operation_name: 操作名称
            context: 上下文信息

        Returns:
            (成功标志, 结果, 恢复结果)
        """
        try:
            # 直接尝试
            result = operation()
            return True, result, None

        except Exception as e:
            # 检查是否是 CAD 相关错误
            if isinstance(e, CADProcessingError):
                logger.info(f"CAD error during {operation_name}, attempting recovery: {e}")

                # 尝试恢复
                recovery_result = self.recovery_manager.recover(
                    e, operation, context
                )

                if recovery_result.success:
                    logger.info(
                        f"Recovery successful for {operation_name} "
                        f"using {recovery_result.strategy_used.value if recovery_result.strategy_used else 'unknown'}"
                    )
                    return True, recovery_result.recovered_value, recovery_result
                else:
                    logger.error(
                        f"Recovery failed for {operation_name}: "
                        f"{recovery_result.remaining_error}"
                    )
                    return False, None, recovery_result

            else:
                # 非 CAD 错误，直接抛出
                logger.error(f"Non-CAD error during {operation_name}: {e}")
                raise


# 装饰器
def with_cad_recovery(
    operation_name: Optional[str] = None,
    max_attempts: int = 3,
):
    """
    CAD 恢复装饰器

    Args:
        operation_name: 操作名称
        max_attempts: 最大恢复尝试次数

    Example:
        @with_cad_recovery("load_step_file")
        def load_step_file(file_path: str):
            ...
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            processor = TolerantCADProcessor(max_recovery_attempts=max_attempts)

            def operation():
                return func(*args, **kwargs)

            name = operation_name or func.__name__
            success, result, recovery = processor.process_with_recovery(
                operation, name, kwargs
            )

            if success:
                return result
            else:
                # 所有恢复都失败，抛出原始错误
                if recovery and recovery.remaining_error:
                    raise recovery.remaining_error
                raise Exception(f"Operation {name} failed after recovery attempts")

        return wrapper


# 容错参数
@dataclass
class TolerantProcessingConfig:
    """容错处理配置"""
    # 重试配置
    max_retry_attempts: int = 3
    retry_delay: float = 0.5  # 秒

    # 参数调整配置
    tolerance_factors: List[float] = field(default_factory=lambda: [1.0, 2.0, 5.0])
    sewing_tolerances: List[float] = field(default_factory=lambda: [0.001, 0.01, 0.1])

    # 降级配置
    enable_degraded_mode: bool = True
    degraded_precision: str = "medium"  # "low", "medium", "high"

    # 缓存配置
    enable_cache: bool = True
    cache_ttl: int = 3600  # 秒

    # 超时配置
    timeout_seconds: float = 300.0
    timeout_check_interval: float = 1.0
