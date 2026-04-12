"""
基础设施错误类

处理数据库、缓存、外部服务等基础设施相关的错误。
"""

from .base import (
    CFDWorkbenchError,
    ErrorCategory,
    ErrorSeverity,
    RetryableError,
)


class DatabaseError(CFDWorkbenchError):
    """
    数据库错误

    当数据库操作失败时抛出。
    """

    def __init__(
        self,
        message: str,
        *,
        query: Optional[str] = None,
        table: Optional[str] = None,
        error_code: Optional[str] = None,
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.INFRASTRUCTURE)
        kwargs.setdefault("severity", ErrorSeverity.ERROR)
        super().__init__(message, **kwargs)

        self.query = query
        self.table = table
        self.error_code = error_code

        if query:
            self.with_detail("query", query[:200])  # 限制长度
        if table:
            self.with_detail("table", table)
        if error_code:
            self.with_detail("error_code", error_code)

    @staticmethod
    def connection_failed() -> "DatabaseError":
        """数据库连接失败"""
        return DatabaseError(
            "Failed to connect to database",
            error_code="CONNECTION_ERROR",
            suggestions=[
                "Check if database server is running",
                "Verify connection string",
                "Check network connectivity",
            ],
        )

    @staticmethod
    def query_failed(query: str, original_error: str) -> "DatabaseError":
        """查询执行失败"""
        return DatabaseError(
            f"Database query failed: {original_error[:100]}",
            query=query,
            error_code="QUERY_ERROR",
        )


class CacheError(CFDWorkbenchError):
    """
    缓存错误

    当缓存操作失败时抛出。
    """

    def __init__(
        self,
        message: str,
        *,
        cache_key: Optional[str] = None,
        operation: str = "",  # get, set, delete
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.INFRASTRUCTURE)
        kwargs.setdefault("severity", ErrorSeverity.WARNING)  # 缓存失败通常不是致命的
        super().__init__(message, operation=operation, **kwargs)

        self.cache_key = cache_key
        self.operation = operation

        if cache_key:
            self.with_detail("cache_key", cache_key)


class ExternalServiceError(RetryableError):
    """
    外部服务错误

    当调用外部服务（OpenFOAM、CAD工具等）失败时抛出。
    """

    def __init__(
        self,
        message: str,
        *,
        service_name: str = "",
        service_type: str = "",  # openfoam, cad_tool, etc.
        status_code: Optional[int] = None,
        response_body: Optional[str] = None,
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.EXTERNAL_SERVICE)
        super().__init__(message, **kwargs)

        self.service_name = service_name
        self.service_type = service_type
        self.status_code = status_code
        self.response_body = response_body

        self.with_detail("service", service_name)
        if service_type:
            self.with_detail("service_type", service_type)
        if status_code:
            self.with_detail("status_code", status_code)

    @staticmethod
    def service_unavailable(service_name: str) -> "ExternalServiceError":
        """服务不可用"""
        return ExternalServiceError(
            f"Service '{service_name}' is currently unavailable",
            service_name=service_name,
            suggestions=[
                f"Check if {service_name} is running",
                "Verify service configuration",
                "Try again later",
            ],
            retry_after=5.0,
        )

    @staticmethod
    def timeout(service_name: str, timeout_seconds: float) -> "ExternalServiceError":
        """服务超时"""
        return ExternalServiceError(
            f"Service '{service_name}' timed out after {timeout_seconds} seconds",
            service_name=service_name,
            retry_after=2.0,
        )
