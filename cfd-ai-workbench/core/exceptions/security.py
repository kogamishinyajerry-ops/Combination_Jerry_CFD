"""
安全相关错误类

处理认证、授权、权限控制等安全相关的错误。
"""

from .base import CFDWorkbenchError, ErrorCategory, ErrorSeverity


class AuthenticationError(CFDWorkbenchError):
    """
    认证错误

    当用户身份验证失败时抛出。
    """

    def __init__(
        self,
        message: str = "Authentication failed",
        *,
        auth_method: str = "",  # password, token, api_key
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.SECURITY)
        kwargs.setdefault("severity", ErrorSeverity.WARNING)
        super().__init__(message, **kwargs)

        self.auth_method = auth_method
        if auth_method:
            self.with_detail("method", auth_method)

    @staticmethod
    def invalid_credentials() -> "AuthenticationError":
        """无效凭据"""
        return AuthenticationError(
            "Invalid username or password",
            auth_method="password",
            suggestions=[
                "Check your username and password",
                "Reset password if forgotten",
            ],
        )

    @staticmethod
    def token_expired() -> "AuthenticationError":
        """令牌过期"""
        return AuthenticationError(
            "Authentication token has expired",
            auth_method="token",
            suggestions=[
                "Log in again to obtain a new token",
                "Check token refresh settings",
            ],
        )

    @staticmethod
    def token_invalid() -> "AuthenticationError":
        """令牌无效"""
        return AuthenticationError(
            "Invalid authentication token",
            auth_method="token",
            suggestions=[
                "Log in to obtain a valid token",
                "Check token format",
            ],
        )


class AuthorizationError(CFDWorkbenchError):
    """
    授权错误

    当用户权限不足时抛出。
    """

    def __init__(
        self,
        message: str = "Access denied",
        *,
        required_permission: str = "",
        required_role: str = "",
        resource: str = "",
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.SECURITY)
        kwargs.setdefault("severity", ErrorSeverity.WARNING)
        super().__init__(message, **kwargs)

        self.required_permission = required_permission
        self.required_role = required_role
        self.resource = resource

        if required_permission:
            self.with_detail("required_permission", required_permission)
        if required_role:
            self.with_detail("required_role", required_role)
        if resource:
            self.with_detail("resource", resource)

    @staticmethod
    def insufficient_permissions(
        required_permission: str,
        resource: str = "",
    ) -> "AuthorizationError":
        """权限不足"""
        return AuthorizationError(
            "You don't have permission to perform this action",
            required_permission=required_permission,
            resource=resource,
            suggestions=[
                f"Contact administrator to request permission: {required_permission}",
                "Check if you're logged in to the correct account",
            ],
        )

    @staticmethod
    def resource_not_accessible(resource: str, resource_type: str = "resource") -> "AuthorizationError":
        """资源不可访问"""
        return AuthorizationError(
            f"You don't have access to this {resource_type}",
            resource=resource,
            suggestions=[
                "Verify you have the correct permissions",
                "Check if the resource exists",
                "Contact the resource owner",
            ],
        )


class RateLimitError(CFDWorkbenchError):
    """
    速率限制错误

    当请求频率超过限制时抛出。
    """

    def __init__(
        self,
        message: str = "Too many requests",
        *,
        retry_after: Optional[float] = None,
        limit: Optional[int] = None,
        window: Optional[str] = None,
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.SECURITY)
        kwargs.setdefault("severity", ErrorSeverity.WARNING)
        super().__init__(message, **kwargs)

        self.retry_after = retry_after
        self.limit = limit
        self.window = window

        if retry_after:
            self.with_detail("retry_after", f"{retry_after:.1f} seconds")
        if limit:
            self.with_detail("limit", f"{limit} requests")
        if window:
            self.with_detail("window", window)

    @staticmethod
    def too_many_requests(
        retry_after: float = 60.0,
        limit: int = 100,
        window: str = "1 minute",
    ) -> "RateLimitError":
        """请求过多"""
        return RateLimitError(
            f"Rate limit exceeded: {limit} requests per {window}",
            retry_after=retry_after,
            limit=limit,
            window=window,
        )
