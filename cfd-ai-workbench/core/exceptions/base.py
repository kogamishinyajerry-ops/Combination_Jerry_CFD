"""
CFD Workbench 基础异常类

定义统一的异常层次结构，支持结构化错误信息。
"""

from __future__ import annotations
import logging
import traceback
import uuid
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional
from datetime import datetime


class ErrorCategory(Enum):
    """错误分类"""
    VALIDATION = "validation"           # 输入验证错误
    INFRASTRUCTURE = "infrastructure"   # 基础设施错误（数据库、缓存等）
    BUSINESS_LOGIC = "business_logic"   # 业务逻辑错误
    EXTERNAL_SERVICE = "external_service"  # 外部服务错误（OpenFOAM、CAD工具等）
    SECURITY = "security"               # 安全相关错误
    CONFIGURATION = "configuration"     # 配置错误
    TIMEOUT = "timeout"                # 超时错误
    RESOURCE = "resource"              # 资源限制错误
    UNKNOWN = "unknown"                # 未知错误


class ErrorSeverity(Enum):
    """错误严重程度"""
    DEBUG = "debug"       # 调试信息
    INFO = "info"         # 一般信息
    WARNING = "warning"   # 警告
    ERROR = "error"       # 错误
    CRITICAL = "critical" # 严重错误
    FATAL = "fatal"       # 致命错误


@dataclass
class ErrorContext:
    """错误上下文信息"""
    error_id: str = field(default_factory=lambda: f"ERR-{uuid.uuid4().hex[:12]}")
    timestamp: datetime = field(default_factory=datetime.utcnow)
    category: ErrorCategory = ErrorCategory.UNKNOWN
    severity: ErrorSeverity = ErrorSeverity.ERROR
    component: str = ""
    operation: str = ""
    user_id: Optional[str] = None
    request_id: Optional[str] = None
    details: Dict[str, Any] = field(default_factory=dict)
    stack_trace: Optional[str] = None
    suggestions: List[str] = field(default_factory=list)
    related_errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "error_id": self.error_id,
            "timestamp": self.timestamp.isoformat(),
            "category": self.category.value,
            "severity": self.severity.value,
            "component": self.component,
            "operation": self.operation,
            "user_id": self.user_id,
            "request_id": self.request_id,
            "details": self.details,
            "suggestions": self.suggestions,
            "related_errors": self.related_errors,
            "stack_trace": self.stack_trace,
        }


class CFDWorkbenchError(Exception):
    """
    CFD Workbench 基础异常类

    所有自定义异常的父类，提供统一的错误处理接口。
    """

    def __init__(
        self,
        message: str,
        *,
        category: ErrorCategory = ErrorCategory.UNKNOWN,
        severity: ErrorSeverity = ErrorSeverity.ERROR,
        component: str = "",
        operation: str = "",
        details: Optional[Dict[str, Any]] = None,
        suggestions: Optional[List[str]] = None,
        cause: Optional[Throwable] = None,
    ):
        super().__init__(message)
        self.message = message
        self.category = category
        self.severity = severity
        self.component = component
        self.operation = operation
        self.details = details or {}
        self.suggestions = suggestions or []
        self.__cause__ = cause

        # 构建错误上下文
        self.context = ErrorContext(
            category=category,
            severity=severity,
            component=component,
            operation=operation,
            details=details,
            suggestions=suggestions,
        )

        # 记录错误
        self._log_error()

    def _log_error(self) -> None:
        """记录错误到日志"""
        logger = logging.getLogger(self.component or "cfd_workbench")

        log_level = {
            ErrorSeverity.DEBUG: logging.DEBUG,
            ErrorSeverity.INFO: logging.INFO,
            ErrorSeverity.WARNING: logging.WARNING,
            ErrorSeverity.ERROR: logging.ERROR,
            ErrorSeverity.CRITICAL: logging.CRITICAL,
            ErrorSeverity.FATAL: logging.CRITICAL,
        }.get(self.severity, logging.ERROR)

        log_message = f"[{self.context.error_id}] {self.message}"
        if self.operation:
            log_message += f" | Operation: {self.operation}"

        # 添加堆栈跟踪（仅在ERROR及以上）
        if self.severity.value in ("error", "critical", "fatal"):
            if logger.isEnabledFor(logging.DEBUG):
                log_message += f"\nStack trace:\n{traceback.format_exc()}"

        logger.log(log_level, log_message, exc_info=self.__cause__ is not None)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于API响应）"""
        return {
            "error_id": self.context.error_id,
            "message": self.message,
            "category": self.category.value,
            "severity": self.severity.value,
            "component": self.component,
            "operation": self.operation,
            "details": self.details,
            "suggestions": self.suggestions,
        }

    def to_json_response(self) -> Dict[str, Any]:
        """转换为 JSON API 响应格式"""
        return {
            "success": False,
            "error": self.to_dict(),
        }

    def with_suggestion(self, suggestion: str) -> "CFDWorkbenchError":
        """添加建议（链式调用支持）"""
        self.suggestions.append(suggestion)
        return self

    def with_detail(self, key: str, value: Any) -> "CFDWorkbenchError":
        """添加详情（链式调用支持）"""
        self.details[key] = value
        return self

    def __str__(self) -> str:
        return self.message

    def __repr__(self) -> str:
        return f"{self.__class__.__name__}('{self.message}')"


class RetryableError(CFDWorkbenchError):
    """
    可重试的错误

    当遇到此类错误时，系统可以尝试重新执行操作。
    """

    def __init__(
        self,
        message: str,
        *,
        retry_after: Optional[float] = None,
        max_retries: int = 3,
        **kwargs,
    ):
        super().__init__(message, **kwargs)
        self.retry_after = retry_after  # 建议重试等待时间（秒）
        self.max_retries = max_retries       # 最大重试次数


class TimeoutError(CFDWorkbenchError, builtin_timeout=TimeoutError):
    """
    超时错误

    当操作执行时间超过预期时抛出。
    """

    def __init__(
        self,
        message: str,
        *,
        timeout_seconds: Optional[float] = None,
        operation: str = "",
        **kwargs,
    ):
        super().__init__(
            message,
            category=ErrorCategory.TIMEOUT,
            operation=operation,
            details={"timeout_seconds": timeout_seconds} if timeout_seconds else None,
            **kwargs,
        )
        self.timeout_seconds = timeout_seconds


class ConfigurationError(CFDWorkbenchError):
    """
    配置错误

    当系统配置不正确或缺失时抛出。
    """

    def __init__(
        self,
        message: str,
        *,
        config_key: Optional[str] = None,
        config_file: Optional[str] = None,
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.CONFIGURATION)
        super().__init__(message, **kwargs)
        self.config_key = config_key
        self.config_file = config_file

        if config_key:
            self.with_detail("config_key", config_key)
        if config_file:
            self.with_detail("config_file", config_file)
