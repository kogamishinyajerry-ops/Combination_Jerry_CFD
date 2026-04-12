"""
错误处理模块

提供统一的错误处理、重试机制、熔断器、输入验证和日志记录。
"""

from .handler import (
    CFDException,
    ValidationError,
    NotFoundError,
    ConflictError,
    ProcessingError,
    ExternalServiceError,
    ConfigurationError,
    ErrorHandler,
    get_error_handler,
    handle_errors,
)

from .retry import (
    RetryStrategy,
    RetryConfig,
    RetryResult,
    RetryError,
    RetryExecutor,
    retry,
    retry_async,
    retry_sync,
    DATABASE_RETRY,
    HTTP_RETRY,
    FILE_IO_RETRY,
    OPENFOAM_RETRY,
)

from .degradation import (
    CircuitState,
    CircuitBreakerConfig,
    CircuitBreaker,
    CircuitBreakerOpenError,
    FallbackRegistry,
    get_fallback_registry,
    circuit_breaker,
    fallback,
    register_default_fallbacks,
)

from .validation import (
    ValidationResult,
    CommonValidators,
    InputSanitizer,
    CaseInputSchema,
    StudyInputSchema,
    OptimizationInputSchema,
    InputValidator,
    get_input_validator,
    validate_input,
)

from .logging_config import (
    StructuredFormatter,
    CFDLoggerAdapter,
    LoggerManager,
    get_logger,
    log_context,
    log_execution,
    init_logging,
)

__all__ = [
    # Handler
    "CFDException",
    "ValidationError",
    "NotFoundError",
    "ConflictError",
    "ProcessingError",
    "ExternalServiceError",
    "ConfigurationError",
    "ErrorHandler",
    "get_error_handler",
    "handle_errors",
    # Retry
    "RetryStrategy",
    "RetryConfig",
    "RetryResult",
    "RetryError",
    "RetryExecutor",
    "retry",
    "retry_async",
    "retry_sync",
    "DATABASE_RETRY",
    "HTTP_RETRY",
    "FILE_IO_RETRY",
    "OPENFOAM_RETRY",
    # Degradation
    "CircuitState",
    "CircuitBreakerConfig",
    "CircuitBreaker",
    "CircuitBreakerOpenError",
    "FallbackRegistry",
    "get_fallback_registry",
    "circuit_breaker",
    "fallback",
    "register_default_fallbacks",
    # Validation
    "ValidationResult",
    "CommonValidators",
    "InputSanitizer",
    "CaseInputSchema",
    "StudyInputSchema",
    "OptimizationInputSchema",
    "InputValidator",
    "get_input_validator",
    "validate_input",
    # Logging
    "StructuredFormatter",
    "CFDLoggerAdapter",
    "LoggerManager",
    "get_logger",
    "log_context",
    "log_execution",
    "init_logging",
]
