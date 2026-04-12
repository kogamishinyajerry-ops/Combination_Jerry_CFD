"""
验证错误类

处理输入验证、数据格式验证等相关的错误。
"""

from .base import CFDWorkbenchError, ErrorCategory, ErrorSeverity


class ValidationErrorCode:
    """验证错误代码"""
    REQUIRED_FIELD_MISSING = "REQUIRED_FIELD_MISSING"
    INVALID_FORMAT = "INVALID_FORMAT"
    INVALID_VALUE = "INVALID_VALUE"
    OUT_OF_RANGE = "OUT_OF_RANGE"
    CONSTRAINT_VIOLATION = "CONSTRAINT_VIOLATION"
    GEOMETRY_INVALID = "GEOMETRY_INVALID"
    FILE_TYPE_INVALID = "FILE_TYPE_INVALID"
    FILE_SIZE_EXCEEDED = "FILE_SIZE_EXCEEDED"
    SCHEMA_VIOLATION = "SCHEMA_VIOLATION"


class ValidationError(CFDWorkbenchError):
    """
    验证错误

    当用户输入或数据验证失败时抛出。
    """

    def __init__(
        self,
        message: str,
        *,
        field_name: Optional[str] = None,
        field_value: Optional[Any] = None,
        error_code: Optional[str] = None,
        allowed_values: Optional[List[Any]] = None,
        **kwargs,
    ):
        kwargs.setdefault("category", ErrorCategory.VALIDATION)
        super().__init__(message, **kwargs)

        self.field_name = field_name
        self.field_value = field_value
        self.error_code = error_code
        self.allowed_values = allowed_values

        # 添加详细信息
        if field_name:
            self.with_detail("field", field_name)
        if field_value is not None:
            self.with_detail("provided_value", str(field_value)[:100])  # 限制长度
        if error_code:
            self.with_detail("error_code", error_code)
        if allowed_values:
            self.with_detail("allowed_values", allowed_values)

    @staticmethod
    def required_field(field_name: str, field_type: str = "field") -> "ValidationError":
        """创建必填字段缺失错误"""
        return ValidationError(
            f"Required {field_type} '{field_name}' is missing",
            field_name=field_name,
            error_code=ValidationErrorCode.REQUIRED_FIELD_MISSING,
        )

    @staticmethod
    def invalid_format(
        field_name: str,
        expected_format: str,
        provided_value: Any = None,
    ) -> "ValidationError":
        """创建格式无效错误"""
        return ValidationError(
            f"Field '{field_name}' must be in {expected_format} format",
            field_name=field_name,
            field_value=provided_value,
            error_code=ValidationErrorCode.INVALID_FORMAT,
        )

    @staticmethod
    def out_of_range(
        field_name: str,
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
        provided_value: Optional[float] = None,
    ) -> "ValidationError":
        """创建超出范围错误"""
        message = f"Field '{field_name}' value is out of range"
        if min_value is not None and max_value is not None:
            message += f" (must be between {min_value} and {max_value})"
        elif min_value is not None:
            message += f" (must be at least {min_value})"
        elif max_value is not None:
            message += f" (must be at most {max_value})"

        return ValidationError(
            message,
            field_name=field_name,
            field_value=provided_value,
            error_code=ValidationErrorCode.OUT_OF_RANGE,
            details={"min_value": min_value, "max_value": max_value},
        )
