"""
输入验证增强

提供统一的输入验证、清理和转换功能。
"""

import re
import logging
from typing import Any, Optional, List, Dict, Type, Tuple, Union, Callable
from datetime import datetime
from pathlib import Path
from enum import Enum
from dataclasses import dataclass

from pydantic import BaseModel, Field, validator, root_validator

logger = logging.getLogger(__name__)


# =============================================================================
# Validation Result
# =============================================================================

@dataclass
class ValidationResult:
    """验证结果"""
    is_valid: bool
    errors: List[str] = None
    warnings: List[str] = None
    cleaned_data: Optional[Dict[str, Any]] = None

    def __post_init__(self):
        if self.errors is None:
            self.errors = []
        if self.warnings is None:
            self.warnings = []


# =============================================================================
# Common Validators
# =============================================================================

class CommonValidators:
    """通用验证器"""

    # 邮箱验证正则
    EMAIL_PATTERN = re.compile(
        r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    )

    # URL 验证正则
    URL_PATTERN = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'  # domain
        r'localhost|'  # localhost
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'  # ip
        r'(?::\d+)?'  # optional port
        r'(?:/?|[/?]\S+)$', re.IGNORECASE
    )

    # OpenFOAM 案例名称验证（字母、数字、下划线）
    CASE_NAME_PATTERN = re.compile(r'^[a-zA-Z][a-zA-Z0-9_]{0,63}$')

    # 文件名验证
    FILENAME_PATTERN = re.compile(r'^[a-zA-Z0-9._-]+$')

    @staticmethod
    def validate_email(value: str) -> ValidationResult:
        """验证邮箱地址"""
        if not value:
            return ValidationResult(
                is_valid=False,
                errors=["Email is required"]
            )

        if not CommonValidators.EMAIL_PATTERN.match(value):
            return ValidationResult(
                is_valid=False,
                errors=[f"Invalid email format: {value}"]
            )

        return ValidationResult(is_valid=True)

    @staticmethod
    def validate_url(value: str) -> ValidationResult:
        """验证 URL"""
        if not value:
            return ValidationResult(
                is_valid=False,
                errors=["URL is required"]
            )

        if not CommonValidators.URL_PATTERN.match(value):
            return ValidationResult(
                is_valid=False,
                errors=[f"Invalid URL format: {value}"]
            )

        return ValidationResult(is_valid=True)

    @staticmethod
    def validate_case_name(value: str) -> ValidationResult:
        """验证 OpenFOAM 案例名称"""
        if not value:
            return ValidationResult(
                is_valid=False,
                errors=["Case name is required"]
            )

        if not CommonValidators.CASE_NAME_PATTERN.match(value):
            return ValidationResult(
                is_valid=False,
                errors=[
                    "Case name must start with a letter, contain only letters, "
                    "numbers, and underscores, and be 64 characters or less"
                ]
            )

        return ValidationResult(is_valid=True)

    @staticmethod
    def validate_filename(value: str) -> ValidationResult:
        """验证文件名"""
        if not value:
            return ValidationResult(
                is_valid=False,
                errors=["Filename is required"]
            )

        if not CommonValidators.FILENAME_PATTERN.match(value):
            return ValidationResult(
                is_valid=False,
                errors=["Filename contains invalid characters"]
            )

        # 检查保留名称
        reserved = ['CON', 'PRN', 'AUX', 'NUL'] + [f'COM{i}' for i in range(1, 10)] + [f'LPT{i}' for i in range(1, 10)]
        base_name = Path(value).stem.upper()
        if base_name in reserved:
            return ValidationResult(
                is_valid=False,
                errors=[f"Filename '{value}' is a reserved system name"]
            )

        return ValidationResult(is_valid=True)

    @staticmethod
    def validate_path_exists(value: str, must_exist: bool = True) -> ValidationResult:
        """验证路径是否存在"""
        if not value:
            return ValidationResult(
                is_valid=False,
                errors=["Path is required"]
            )

        path = Path(value)

        if must_exist and not path.exists():
            return ValidationResult(
                is_valid=False,
                errors=[f"Path does not exist: {value}"]
            )

        return ValidationResult(is_valid=True)

    @staticmethod
    def validate_range(
        value: float,
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
        field_name: str = "value",
    ) -> ValidationResult:
        """验证数值范围"""
        errors = []

        if min_value is not None and value < min_value:
            errors.append(f"{field_name} must be >= {min_value}")

        if max_value is not None and value > max_value:
            errors.append(f"{field_name} must be <= {max_value}")

        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors if errors else None,
        )

    @staticmethod
    def validate_length(
        value: Any,
        min_length: Optional[int] = None,
        max_length: Optional[int] = None,
        field_name: str = "value",
    ) -> ValidationResult:
        """验证长度"""
        errors = []
        length = len(value) if value is not None else 0

        if min_length is not None and length < min_length:
            errors.append(f"{field_name} must be at least {min_length} characters")

        if max_length is not None and length > max_length:
            errors.append(f"{field_name} must be at most {max_length} characters")

        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors if errors else None,
        )


# =============================================================================
# Input Sanitizers
# =============================================================================

class InputSanitizer:
    """输入清理器"""

    @staticmethod
    def sanitize_string(value: str, max_length: int = 1000) -> str:
        """清理字符串输入"""
        if not value:
            return ""

        # 去除首尾空白
        value = value.strip()

        # 限制长度
        if len(value) > max_length:
            value = value[:max_length]
            logger.warning(f"String truncated to {max_length} characters")

        return value

    @staticmethod
    def sanitize_html(value: str) -> str:
        """清理 HTML 输入（移除危险标签）"""
        if not value:
            return ""

        # 移除脚本标签
        value = re.sub(r'<script\b[^<]*(?:(?!<\/script>)<[^<]*)*<\/script>', '', value, flags=re.IGNORECASE)
        value = re.sub(r'<\s*script[^>]*>|<\s*/\s*script>', '', value, flags=re.IGNORECASE)

        # 移除事件处理器
        value = re.sub(r'\bon\w+\s*=', '', value, flags=re.IGNORECASE)

        return value

    @staticmethod
    def sanitize_path(value: str) -> str:
        """清理路径输入"""
        if not value:
            return ""

        # 规范化路径
        path = Path(value).resolve()

        # 防止路径遍历
        try:
            # 确保路径在允许的范围内
            path_str = str(path)
            if '..' in path_str:
                logger.warning(f"Path traversal attempt detected: {value}")
                return ""

            return path_str
        except (ValueError, RuntimeError):
            logger.warning(f"Invalid path: {value}")
            return ""

    @staticmethod
    def sanitize_command(value: str) -> str:
        """清理命令行输入"""
        if not value:
            return ""

        # 移除管道和重定向（基本安全）
        dangerous = ['|', '&', ';', '`', '$', '(', ')', '<', '>', '\n', '\r']
        for char in dangerous:
            if char in value:
                logger.warning(f"Dangerous character in command: {char}")
                return ""

        return value.strip()


# =============================================================================
# Schema Validators
# =============================================================================

class CaseInputSchema(BaseModel):
    """案例输入验证模式"""
    name: str = Field(..., min_length=1, max_length=64)
    description: Optional[str] = Field(None, max_length=1000)
    solver: Optional[str] = Field(None, pattern=r'^[a-zA-Z][a-zA-Z0-9]*$')
    num_cores: int = Field(1, ge=1, le=256)

    @validator('name')
    def validate_name(cls, v):
        result = CommonValidators.validate_case_name(v)
        if not result.is_valid:
            raise ValueError(result.errors[0])
        return v

    @validator('solver')
    def validate_solver(cls, v):
        if v:
            # 已知求解器列表
            known_solvers = [
                'simpleFoam', 'pimpleFoam', 'pimpleDyMFoam',
                'sonicFoam', 'rhoPimpleFoam', 'interFoam',
                'chtMultiRegionFoam', 'buoyantSimpleFoam',
            ]
            if v not in known_solvers:
                logger.warning(f"Unknown solver: {v}")
        return v


class StudyInputSchema(BaseModel):
    """研究输入验证模式"""
    name: str = Field(..., min_length=1, max_length=128)
    num_samples: int = Field(10, ge=1, le=10000)
    sampling_method: str = Field("latin_hypercube", pattern=r'^(full_factorial|latin_hypercube|random|sobol)$')
    parallel: bool = False
    num_cores: Optional[int] = Field(None, ge=1, le=256)

    @root_validator(skip_on_failure=True)
    def validate_parallel_cores(cls, values):
        if values.get('parallel') and not values.get('num_cores'):
            values['num_cores'] = 4
        return values


class OptimizationInputSchema(BaseModel):
    """优化输入验证模式"""
    method: str = Field("genetic", pattern=r'^(genetic|bayesian|grid_search|random)$')
    max_iterations: int = Field(100, ge=1, le=10000)
    population_size: Optional[int] = Field(None, ge=1, le=1000)
    target: str = Field("minimize", pattern=r'^(minimize|maximize)$')

    @root_validator(skip_on_failure=True)
    def validate_method_params(cls, values):
        method = values.get('method')
        population = values.get('population_size')

        if method == 'genetic' and not population:
            values['population_size'] = 50
        elif method != 'genetic' and population:
            values['population_size'] = None

        return values


# =============================================================================
# Composite Validator
# =============================================================================

class InputValidator:
    """输入验证器"""

    def __init__(self):
        self.validators: Dict[str, Callable] = {
            'email': CommonValidators.validate_email,
            'url': CommonValidators.validate_url,
            'case_name': CommonValidators.validate_case_name,
            'filename': CommonValidators.validate_filename,
        }
        self.sanitizers: Dict[str, Callable] = {
            'string': InputSanitizer.sanitize_string,
            'html': InputSanitizer.sanitize_html,
            'path': InputSanitizer.sanitize_path,
            'command': InputSanitizer.sanitize_command,
        }

    def validate(
        self,
        data: Dict[str, Any],
        rules: Dict[str, List[str]],
    ) -> ValidationResult:
        """
        验证输入数据

        Args:
            data: 输入数据字典
            rules: 验证规则，格式: {字段名: [验证器名称, ...]}

        Example:
            validator.validate(
                {"email": "user@example.com"},
                {"email": ["email", "required"]}
            )
        """
        errors = []
        warnings = []
        cleaned = {}

        for field, field_rules in rules.items():
            value = data.get(field)

            # 检查必填
            if "required" in field_rules and not value:
                errors.append(f"{field} is required")
                continue

            if value is None:
                cleaned[field] = None
                continue

            # 应用验证器
            for rule in field_rules:
                if rule == "required":
                    continue

                if rule in self.validators:
                    result = self.validators[rule](value)
                    if not result.is_valid:
                        errors.extend([f"{field}: {e}" for e in result.errors])

        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            cleaned_data=cleaned if cleaned else None,
        )

    def sanitize(
        self,
        data: Dict[str, Any],
        rules: Dict[str, str],
    ) -> Dict[str, Any]:
        """
        清理输入数据

        Args:
            data: 输入数据字典
            rules: 清理规则，格式: {字段名: 清理器名称}

        Example:
            validator.sanitize(
                {"description": "<script>alert('xss')</script>Hello"},
                {"description": "html"}
            )
        """
        cleaned = {}

        for field, rule in rules.items():
            value = data.get(field)
            if value is None:
                cleaned[field] = None
                continue

            if rule in self.sanitizers:
                cleaned[field] = self.sanitizers[rule](value)
            else:
                cleaned[field] = value

        # 保留未指定规则的字段
        for field, value in data.items():
            if field not in rules:
                cleaned[field] = value

        return cleaned


# 全局验证器实例
_validator: Optional[InputValidator] = None


def get_input_validator() -> InputValidator:
    """获取全局输入验证器"""
    global _validator
    if _validator is None:
        _validator = InputValidator()
    return _validator


# =============================================================================
# Decorators
# =============================================================================

def validate_input(schema: Type[BaseModel]):
    """
    输入验证装饰器

    Args:
        schema: Pydantic 模型类

    Example:
        @validate_input(CaseInputSchema)
        async def create_case(data: dict):
            ...
    """
    def decorator(func: Callable):
        from functools import wraps

        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            if 'data' in kwargs:
                try:
                    kwargs['data'] = schema(**kwargs['data']).dict()
                except Exception as e:
                    from core.errors.handler import ValidationError
                    raise ValidationError(
                        message=f"Input validation failed: {str(e)}",
                        details={"errors": str(e)},
                    )
            return await func(*args, **kwargs)

        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            if 'data' in kwargs:
                try:
                    kwargs['data'] = schema(**kwargs['data']).dict()
                except Exception as e:
                    from core.errors.handler import ValidationError
                    raise ValidationError(
                        message=f"Input validation failed: {str(e)}",
                        details={"errors": str(e)},
                    )
            return func(*args, **kwargs)

        import asyncio
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator
