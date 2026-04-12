"""
全局错误处理中间件

为 FastAPI 应用提供统一的异常处理和错误响应格式。
"""

from __future__ import annotations

import logging
import traceback
import uuid
from datetime import datetime
from typing import Any, Dict, Optional, Tuple, Union

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from ..exceptions import (
    CFDWorkbenchError,
    ValidationError,
    DatabaseError,
    CacheError,
    ExternalServiceError,
    CADProcessingError,
    MeshGenerationError,
    SimulationError,
    PostProcessingError,
    AuthenticationError,
    AuthorizationError,
    RateLimitError,
    TimeoutError as CFDTimeoutError,
    ErrorCategory,
    ErrorSeverity,
)

logger = logging.getLogger("cfd_workbench.error_handler")


class ErrorResponse:
    """标准错误响应格式"""

    def __init__(
        self,
        success: bool = False,
        error_id: str = "",
        message: str = "",
        category: str = "",
        severity: str = "",
        component: str = "",
        operation: str = "",
        details: Optional[Dict[str, Any]] = None,
        suggestions: Optional[list] = None,
        timestamp: Optional[str] = None,
    ):
        self.success = success
        self.error_id = error_id or f"ERR-{uuid.uuid4().hex[:12]}"
        self.message = message
        self.category = category
        self.severity = severity
        self.component = component
        self.operation = operation
        self.details = details or {}
        self.suggestions = suggestions or []
        self.timestamp = timestamp or datetime.utcnow().isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "success": self.success,
            "error": {
                "error_id": self.error_id,
                "message": self.message,
                "category": self.category,
                "severity": self.severity,
                "component": self.component,
                "operation": self.operation,
                "details": self.details,
                "suggestions": self.suggestions,
            },
            "timestamp": self.timestamp,
        }


async def cfd_exception_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """
    统一异常处理器

    捕获所有异常并转换为标准错误响应。
    """
    # 记录错误
    error_id = f"ERR-{uuid.uuid4().hex[:12]}"

    # 确定状态码
    status_code = status.HTTP_500_INTERNAL_SERVER_ERROR

    # 根据异常类型构建响应
    if isinstance(exc, CFDWorkbenchError):
        response = exc.to_json_response()
        response["timestamp"] = datetime.utcnow().isoformat()

        # 根据严重程度确定状态码
        severity_map = {
            "debug": 200,
            "info": 200,
            "warning": 200,
            "error": 400,
            "critical": 500,
            "fatal": 503,
        }
        status_code = severity_map.get(exc.severity.value, 400)

        # 特殊状态码映射
        if isinstance(exc, ValidationError):
            status_code = 400
        elif isinstance(exc, AuthenticationError):
            status_code = 401
        elif isinstance(exc, AuthorizationError):
            status_code = 403
        elif isinstance(exc, RateLimitError):
            status_code = 429
            # 添加重试头
            headers = {"Retry-After": str(exc.retry_after)} if hasattr(exc, 'retry_after') else {}
            return JSONResponse(content=response, status_code=status_code, headers=headers)

        logger.warning(
            f"[{error_id}] {exc.__class__.__name__}: {exc.message} "
            f"| {request.method} {request.url.path}"
        )
        return JSONResponse(content=response, status_code=status_code)

    # 处理标准库异常
    elif isinstance(exc, ValueError):
        status_code = 400
        response = ErrorResponse(
            message=f"Invalid value: {str(exc)}",
            category="validation",
            severity="error",
            operation=f"{request.method} {request.url.path}",
        )
        logger.warning(f"[{error_id}] ValueError: {exc}")

    elif isinstance(exc, KeyError):
        status_code = 400
        response = ErrorResponse(
            message=f"Missing required field: {str(exc)}",
            category="validation",
            severity="error",
            operation=f"{request.method} {request.url.path}",
        )
        logger.warning(f"[{error_id}] KeyError: {exc}")

    elif isinstance(exc, FileNotFoundError):
        status_code = 404
        response = ErrorResponse(
            message=f"Resource not found: {str(exc)}",
            category="resource",
            severity="error",
            operation=f"{request.method} {request.url.path}",
        )
        logger.warning(f"[{error_id}] FileNotFoundError: {exc}")

    elif isinstance(exc, PermissionError):
        status_code = 403
        response = ErrorResponse(
            message=f"Permission denied: {str(exc)}",
            category="security",
            severity="warning",
            operation=f"{request.method} {request.url.path}",
        )
        logger.warning(f"[{error_id}] PermissionError: {exc}")

    # 处理未捕获的异常
    else:
        status_code = 500
        response = ErrorResponse(
            message="Internal server error",
            category="unknown",
            severity="critical",
            operation=f"{request.method} {request.url.path}",
            details={"error_type": exc.__class__.__name__},
        )
        logger.error(
            f"[{error_id}] Unhandled exception: {exc.__class__.__name__}: {exc}\n"
            f"Stack trace:\n{traceback.format_exc()}"
        )

    return JSONResponse(content=response.to_dict(), status_code=status_code)


class ErrorHandlingMiddleware(BaseHTTPMiddleware):
    """
    错误处理中间件

    捕获所有未处理异常并转换为标准错误响应。
    """

    def __init__(self, app: ASGIApp, debug: bool = False):
        super().__init__(app)
        self.debug = debug

    async def dispatch(self, request, call_next):
        try:
            response = await call_next(request)
            return response
        except Exception as exc:
            # 使用统一异常处理器
            return await cfd_exception_handler(request, exc)


def setup_error_handling(app, debug: bool = False) -> None:
    """
    设置应用的全局错误处理

    Args:
        app: FastAPI 应用实例
        debug: 是否启用调试模式（返回完整堆栈跟踪）
    """
    # 注册异常处理器
    app.add_exception_handler(CFDWorkbenchError, cfd_exception_handler)
    app.add_exception_handler(Exception, cfd_exception_handler)

    # 添加中间件
    app.add_middleware(ErrorHandlingMiddleware, debug=debug)

    logger.info("Global error handling middleware registered")


# 便捷函数
def handle_error(
    message: str,
    category: ErrorCategory = ErrorCategory.UNKNOWN,
    severity: ErrorSeverity = ErrorSeverity.ERROR,
    details: Optional[Dict[str, Any]] = None,
    suggestions: Optional[list] = None,
) -> Dict[str, Any]:
    """
    创建标准错误响应（用于手动错误处理）

    Args:
        message: 错误消息
        category: 错误分类
        severity: 错误严重程度
        details: 详细信息
        suggestions: 建议列表

    Returns:
        标准错误响应字典
    """
    response = ErrorResponse(
        message=message,
        category=category.value,
        severity=severity.value,
        details=details,
        suggestions=suggestions or [],
    )
    return response.to_dict()


def retry_on_error(
    max_retries: int = 3,
    retry_exceptions: Tuple[type] = (ExternalServiceError, DatabaseError, CacheError),
):
    """
    错误重试装饰器

    当遇到指定类型的异常时自动重试。

    Args:
        max_retries: 最大重试次数
        retry_exceptions: 需要重试的异常类型元组
    """
    import asyncio
    import functools

    def decorator(func):
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None
            for attempt in range(max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except retry_exceptions as e:
                    last_exception = e
                    if attempt < max_retries:
                        # 检查是否有建议的重试等待时间
                        retry_after = getattr(e, 'retry_after', 1.0)
                        logger.warning(
                            f"Retry {attempt + 1}/{max_retries} after {retry_after}s: "
                            f"{e.__class__.__name__}: {e.message}"
                        )
                        await asyncio.sleep(retry_after)
                    else:
                        break
            # 所有重试都失败
            raise last_exception
        return wrapper
    return decorator
