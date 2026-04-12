"""
CFD Workbench 统一异常处理系统

提供结构化的错误类型和处理机制，改善调试和用户体验。
"""

from .base import CFDWorkbenchError, ErrorCategory, ErrorSeverity, ErrorContext
from .validation import (
    ValidationError,
    ValidationErrorCode,
)
from .infrastructure import (
    DatabaseError,
    CacheError,
    ExternalServiceError,
)
from .business import (
    CADProcessingError,
    MeshGenerationError,
    SimulationError,
    PostProcessingError,
)
from .security import (
    AuthenticationError,
    AuthorizationError,
    RateLimitError,
)

__all__ = [
    # 基础异常
    "CFDWorkbenchError",
    "ErrorCategory",
    "ErrorSeverity",
    "ErrorContext",
    # 验证异常
    "ValidationError",
    "ValidationErrorCode",
    # 基础设施异常
    "DatabaseError",
    "CacheError",
    "ExternalServiceError",
    # 业务异常
    "CADProcessingError",
    "MeshGenerationError",
    "SimulationError",
    "PostProcessingError",
    # 安全异常
    "AuthenticationError",
    "AuthorizationError",
    "RateLimitError",
]
