"""
统一错误处理中间件

提供全局异常捕获、格式化错误响应和错误日志记录。
"""

import logging
import traceback
from typing import Any, Dict, Optional, Type, Union, Callable, Tuple
from functools import wraps
from datetime import datetime

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
import pydantic
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

logger = logging.getLogger(__name__)


# =============================================================================
# Error Classes
# =============================================================================

class CFDException(Exception):
    """CFD-AI 基础异常类"""

    def __init__(
        self,
        message: str,
        code: str = "CFD_ERROR",
        status_code: int = 500,
        details: Optional[Dict[str, Any]] = None,
    ):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
                "timestamp": datetime.utcnow().isoformat(),
            }
        }


class ValidationError(CFDException):
    """输入验证错误"""

    def __init__(
        self,
        message: str,
        field: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        details = details or {}
        if field:
            details["field"] = field
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=400,
            details=details,
        )


class NotFoundError(CFDException):
    """资源未找到错误"""

    def __init__(
        self,
        message: str,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
    ):
        details = {}
        if resource_type:
            details["resource_type"] = resource_type
        if resource_id:
            details["resource_id"] = resource_id
        super().__init__(
            message=message,
            code="NOT_FOUND",
            status_code=404,
            details=details,
        )


class ConflictError(CFDException):
    """资源冲突错误"""

    def __init__(
        self,
        message: str,
        conflict_type: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        details = details or {}
        if conflict_type:
            details["conflict_type"] = conflict_type
        super().__init__(
            message=message,
            code="CONFLICT",
            status_code=409,
            details=details,
        )


class ProcessingError(CFDException):
    """处理过程错误"""

    def __init__(
        self,
        message: str,
        step: Optional[str] = None,
        retryable: bool = False,
        details: Optional[Dict[str, Any]] = None,
    ):
        details = details or {}
        if step:
            details["step"] = step
        details["retryable"] = retryable
        super().__init__(
            message=message,
            code="PROCESSING_ERROR",
            status_code=422,
            details=details,
        )


class ExternalServiceError(CFDException):
    """外部服务错误"""

    def __init__(
        self,
        message: str,
        service: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        details = details or {}
        if service:
            details["service"] = service
        super().__init__(
            message=message,
            code="EXTERNAL_SERVICE_ERROR",
            status_code=502,
            details=details,
        )


class ConfigurationError(CFDException):
    """配置错误"""

    def __init__(
        self,
        message: str,
        config_key: Optional[str] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        details = details or {}
        if config_key:
            details["config_key"] = config_key
        super().__init__(
            message=message,
            code="CONFIGURATION_ERROR",
            status_code=500,
            details=details,
        )


# =============================================================================
# Error Handler Middleware
# =============================================================================

class ErrorHandler:
    """统一错误处理器"""

    def __init__(self, debug: bool = False):
        self.debug = debug
        self._error_handlers: Dict[Type[Exception], Callable] = {
            ValidationError: self._handle_validation_error,
            NotFoundError: self._handle_not_found_error,
            ConflictError: self._handle_conflict_error,
            ProcessingError: self._handle_processing_error,
            ExternalServiceError: self._handle_external_service_error,
            ConfigurationError: self._handle_configuration_error,
            # 第三方异常
            pydantic.ValidationError: self._handle_pydantic_validation,
            SQLAlchemyError: self._handle_database_error,
            IntegrityError: self._handle_integrity_error,
        }

    async def __call__(self, request: Request, call_next):
        """ASGI 中间件"""
        try:
            response = await call_next(request)
            return response
        except Exception as exc:
            return await self.handle_exception(request, exc)

    async def handle_exception(
        self,
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        """处理异常并返回格式化响应"""

        # 查找匹配的错误处理器
        for exc_type, handler in self._error_handlers.items():
            if isinstance(exc, exc_type):
                return handler(request, exc)

        # 未处理的异常
        return self._handle_unknown_error(request, exc)

    def _format_response(
        self,
        code: str,
        message: str,
        status_code: int,
        details: Optional[Dict[str, Any]] = None,
        exc: Optional[Exception] = None,
    ) -> JSONResponse:
        """格式化错误响应"""
        response_data = {
            "error": {
                "code": code,
                "message": message,
                "timestamp": datetime.utcnow().isoformat(),
            }
        }

        if details:
            response_data["error"]["details"] = details

        if self.debug and exc:
            response_data["error"]["traceback"] = traceback.format_exc()
            response_data["error"]["exception_type"] = type(exc).__name__

        # 记录错误
        self._log_error(code, message, status_code, exc)

        return JSONResponse(
            status_code=status_code,
            content=response_data,
        )

    def _log_error(
        self,
        code: str,
        message: str,
        status_code: int,
        exc: Optional[Exception],
    ):
        """记录错误日志"""
        log_level = logging.WARNING if status_code < 500 else logging.ERROR

        logger.log(
            log_level,
            f"[{code}] {message}",
            extra={
                "error_code": code,
                "status_code": status_code,
                "exception": str(exc) if exc else None,
            },
            exc_info=exc if log_level == logging.ERROR else None,
        )

    # ========================================================================
    # Specific Error Handlers
    # ========================================================================

    def _handle_validation_error(
        self,
        request: Request,
        exc: ValidationError,
    ) -> JSONResponse:
        return self._format_response(
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
            details=exc.details,
        )

    def _handle_not_found_error(
        self,
        request: Request,
        exc: NotFoundError,
    ) -> JSONResponse:
        return self._format_response(
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
            details=exc.details,
        )

    def _handle_conflict_error(
        self,
        request: Request,
        exc: ConflictError,
    ) -> JSONResponse:
        return self._format_response(
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
            details=exc.details,
        )

    def _handle_processing_error(
        self,
        request: Request,
        exc: ProcessingError,
    ) -> JSONResponse:
        return self._format_response(
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
            details=exc.details,
            exc=exc,
        )

    def _handle_external_service_error(
        self,
        request: Request,
        exc: ExternalServiceError,
    ) -> JSONResponse:
        return self._format_response(
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
            details=exc.details,
            exc=exc,
        )

    def _handle_configuration_error(
        self,
        request: Request,
        exc: ConfigurationError,
    ) -> JSONResponse:
        return self._format_response(
            code=exc.code,
            message=exc.message,
            status_code=exc.status_code,
            details=exc.details,
            exc=exc,
        )

    # ========================================================================
    # Third-party Error Handlers
    # ========================================================================

    def _handle_pydantic_validation(
        self,
        request: Request,
        exc: pydantic.ValidationError,
    ) -> JSONResponse:
        """处理 Pydantic 验证错误"""
        details = {
            "errors": [
                {
                    "location": " -> ".join(str(loc) for loc in error["loc"]),
                    "message": error["msg"],
                    "type": error["type"],
                }
                for error in exc.errors()
            ]
        }
        return self._format_response(
            code="VALIDATION_ERROR",
            message="输入数据验证失败",
            status_code=400,
            details=details,
        )

    def _handle_database_error(
        self,
        request: Request,
        exc: SQLAlchemyError,
    ) -> JSONResponse:
        """处理数据库错误"""
        return self._format_response(
            code="DATABASE_ERROR",
            message="数据库操作失败",
            status_code=500,
            details={"detail": str(exc)} if self.debug else {},
            exc=exc,
        )

    def _handle_integrity_error(
        self,
        request: Request,
        exc: IntegrityError,
    ) -> JSONResponse:
        """处理完整性约束错误"""
        return self._format_response(
            code="INTEGRITY_ERROR",
            message="数据完整性约束冲突",
            status_code=409,
            details={"detail": str(exc)} if self.debug else {},
            exc=exc,
        )

    def _handle_unknown_error(
        self,
        request: Request,
        exc: Exception,
    ) -> JSONResponse:
        """处理未知错误"""
        return self._format_response(
            code="INTERNAL_ERROR",
            message="服务器内部错误",
            status_code=500,
            details={"detail": str(exc)} if self.debug else {},
            exc=exc,
        )


# =============================================================================
# Decorators
# =============================================================================

def handle_errors(
    error_map: Optional[Dict[Type[Exception], Tuple[str, int]]] = None,
    default_message: str = "操作失败",
):
    """
    错误处理装饰器

    Args:
        error_map: 异常类型到 (错误代码, 状态码) 的映射
        default_message: 默认错误消息

    Example:
        @handle_errors({
            ValueError: ("INVALID_INPUT", 400),
            FileNotFoundError: ("NOT_FOUND", 404),
        })
        async def my_function():
            ...
    """
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            try:
                return await func(*args, **kwargs)
            except CFDException:
                raise
            except Exception as exc:
                # 查找映射
                for exc_type, (code, status_code) in (error_map or {}).items():
                    if isinstance(exc, exc_type):
                        raise CFDException(
                            message=str(exc) or default_message,
                            code=code,
                            status_code=status_code,
                        )
                # 未知错误
                raise

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            try:
                return func(*args, **kwargs)
            except CFDException:
                raise
            except Exception as exc:
                for exc_type, (code, status_code) in (error_map or {}).items():
                    if isinstance(exc, exc_type):
                        raise CFDException(
                            message=str(exc) or default_message,
                            code=code,
                            status_code=status_code,
                        )
                raise

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


# =============================================================================
# Global Instance
# =============================================================================

_error_handler: Optional[ErrorHandler] = None


def get_error_handler() -> ErrorHandler:
    """获取全局错误处理器"""
    global _error_handler
    if _error_handler is None:
        from core.config import get_config
        config = get_config()
        debug = config.get("app", {}).get("debug", False)
        _error_handler = ErrorHandler(debug=debug)
    return _error_handler
