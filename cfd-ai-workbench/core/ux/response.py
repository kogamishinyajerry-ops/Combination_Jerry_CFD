"""
用户体验优化 - API 响应优化

提供友好的 API 响应格式和错误消息。
"""

import logging
from typing import Any, Optional, Dict, List, Union
from datetime import datetime
from enum import Enum
from dataclasses import dataclass, field

from fastapi import Response
from fastapi.responses import JSONResponse

logger = logging.getLogger(__name__)


# =============================================================================
# Response Models
# =============================================================================

class ResponseStatus(str, Enum):
    """响应状态"""
    SUCCESS = "success"
    ERROR = "error"
    PARTIAL = "partial"
    PENDING = "pending"


@dataclass
class APIResponse:
    """
    标准 API 响应格式

    提供一致的响应结构，包含状态、消息、数据等。
    """
    status: ResponseStatus
    message: str
    data: Optional[Any] = None
    errors: Optional[List[Dict[str, Any]]] = None
    warnings: Optional[List[str]] = None
    metadata: Optional[Dict[str, Any]] = None
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    request_id: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {
            "status": self.status.value,
            "message": self.message,
            "timestamp": self.timestamp,
        }

        if self.data is not None:
            result["data"] = self.data

        if self.errors:
            result["errors"] = self.errors

        if self.warnings:
            result["warnings"] = self.warnings

        if self.metadata:
            result["metadata"] = self.metadata

        if self.request_id:
            result["request_id"] = self.request_id

        return result

    def to_json_response(self, status_code: int = 200) -> JSONResponse:
        """转换为 FastAPI JSONResponse"""
        return JSONResponse(
            status_code=status_code,
            content=self.to_dict(),
        )


class PaginationInfo:
    """分页信息"""

    def __init__(
        self,
        page: int,
        page_size: int,
        total: int,
    ):
        self.page = page
        self.page_size = page_size
        self.total = total
        self.total_pages = (total + page_size - 1) // page_size if page_size > 0 else 0
        self.has_next = page < self.total_pages
        self.has_prev = page > 1

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "page": self.page,
            "page_size": self.page_size,
            "total": self.total,
            "total_pages": self.total_pages,
            "has_next": self.has_next,
            "has_prev": self.has_prev,
        }


@dataclass
class PaginatedResponse(APIResponse):
    """
    分页响应

    用于返回分页列表数据。
    """
    pagination: Optional[PaginationInfo] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = super().to_dict()
        if self.pagination:
            result["pagination"] = self.pagination.to_dict()
        return result


# =============================================================================
# Response Builders
# =============================================================================

class ResponseBuilder:
    """响应构建器"""

    @staticmethod
    def success(
        message: str = "操作成功",
        data: Optional[Any] = None,
        metadata: Optional[Dict[str, Any]] = None,
        request_id: Optional[str] = None,
    ) -> APIResponse:
        """构建成功响应"""
        return APIResponse(
            status=ResponseStatus.SUCCESS,
            message=message,
            data=data,
            metadata=metadata,
            request_id=request_id,
        )

    @staticmethod
    def error(
        message: str,
        errors: Optional[List[Dict[str, Any]]] = None,
        data: Optional[Any] = None,
        request_id: Optional[str] = None,
    ) -> APIResponse:
        """构建错误响应"""
        return APIResponse(
            status=ResponseStatus.ERROR,
            message=message,
            data=data,
            errors=errors or [],
            request_id=request_id,
        )

    @staticmethod
    def validation_error(
        message: str = "输入验证失败",
        field_errors: Optional[Dict[str, str]] = None,
        request_id: Optional[str] = None,
    ) -> APIResponse:
        """构建验证错误响应"""
        errors = [
            {"field": field, "message": msg}
            for field, msg in (field_errors or {}).items()
        ]
        return APIResponse(
            status=ResponseStatus.ERROR,
            message=message,
            errors=errors,
            request_id=request_id,
        )

    @staticmethod
    def not_found(
        resource_type: str = "资源",
        resource_id: Optional[str] = None,
        request_id: Optional[str] = None,
    ) -> APIResponse:
        """构建未找到响应"""
        message = f"{resource_type}不存在"
        if resource_id:
            message = f"{resource_type} '{resource_id}' 不存在"

        return APIResponse(
            status=ResponseStatus.ERROR,
            message=message,
            errors=[
                {
                    "code": "NOT_FOUND",
                    "resource_type": resource_type,
                    "resource_id": resource_id,
                }
            ],
            request_id=request_id,
        )

    @staticmethod
    def paginated(
        items: List[Any],
        page: int,
        page_size: int,
        total: int,
        message: str = "查询成功",
        request_id: Optional[str] = None,
    ) -> PaginatedResponse:
        """构建分页响应"""
        pagination = PaginationInfo(page, page_size, total)

        return PaginatedResponse(
            status=ResponseStatus.SUCCESS,
            message=message,
            data=items,
            pagination=pagination,
            request_id=request_id,
        )

    @staticmethod
    def partial(
        message: str,
        data: Optional[Any] = None,
        warnings: Optional[List[str]] = None,
        request_id: Optional[str] = None,
    ) -> APIResponse:
        """构建部分成功响应"""
        return APIResponse(
            status=ResponseStatus.PARTIAL,
            message=message,
            data=data,
            warnings=warnings,
            request_id=request_id,
        )

    @staticmethod
    def pending(
        message: str = "处理中",
        task_id: Optional[str] = None,
        estimated_time: Optional[int] = None,
        request_id: Optional[str] = None,
    ) -> APIResponse:
        """构建处理中响应"""
        metadata = {}
        if task_id:
            metadata["task_id"] = task_id
        if estimated_time:
            metadata["estimated_time"] = estimated_time

        return APIResponse(
            status=ResponseStatus.PENDING,
            message=message,
            metadata=metadata if metadata else None,
            request_id=request_id,
        )


# =============================================================================
# Error Message Helpers
# =============================================================================

class ErrorMessageHelper:
    """错误消息助手

    将技术错误转换为用户友好的错误消息。
    """

    # 错误类型到友好消息的映射
    ERROR_MESSAGES = {
        # 数据库错误
        "IntegrityError": "数据冲突，请检查输入是否重复",
        "OperationalError": "数据库操作失败，请稍后重试",

        # 网络错误
        "ConnectionError": "无法连接到服务器，请检查网络连接",
        "TimeoutError": "请求超时，请稍后重试",

        # 文件错误
        "FileNotFoundError": "文件不存在",
        "PermissionError": "没有权限访问该文件",

        # 验证错误
        "ValidationError": "输入数据格式不正确",
        "ValueError": "输入的值不正确",

        # OpenFOAM 错误
        "OpenFOAMError": "OpenFOAM 执行失败",
        "MeshError": "网格生成失败",
        "SolverError": "求解器执行失败",
    }

    @classmethod
    def get_friendly_message(
        cls,
        error: Exception,
        context: Optional[str] = None,
    ) -> str:
        """
        获取友好的错误消息

        Args:
            error: 异常对象
            context: 上下文信息

        Returns:
            用户友好的错误消息
        """
        error_type = type(error).__name__
        error_msg = str(error)

        # 查找预定义消息
        if error_type in cls.ERROR_MESSAGES:
            friendly = cls.ERROR_MESSAGES[error_type]

            # 添加上下文
            if context:
                return f"{context}: {friendly}"

            return friendly

        # OpenFOAM 相关错误的特殊处理
        if "OpenFOAM" in error_type or "foam" in error_type.lower():
            return cls._parse_openfoam_error(error_msg, context)

        # 网格相关错误
        if "mesh" in error_type.lower() or "网格" in error_msg:
            return f"网格生成失败: {error_msg}"

        # 求解器相关错误
        if "solver" in error_type.lower() or "求解器" in error_msg:
            return f"求解器执行失败: {error_msg}"

        # 默认返回原始消息
        if context:
            return f"{context}: {error_msg}"

        return error_msg

    @classmethod
    def _parse_openfoam_error(
        cls,
        error_msg: str,
        context: Optional[str] = None,
    ) -> str:
        """解析 OpenFOAM 错误消息"""
        # 常见 OpenFOAM 错误模式
        patterns = [
            (r"keyword .* is undefined", "未定义的关键字"),
            (r"expected.*, found.*", "语法错误"),
            (r"FOAM fatal", "致命错误"),
            (r"No.*files found", "文件未找到"),
            (r"Maximum number of iterations exceeded", "超过最大迭代次数"),
            (r"Solution singularity", "解出现奇点"),
        ]

        import re
        for pattern, message in patterns:
            if re.search(pattern, error_msg):
                return f"OpenFOAM 错误: {message}"

        return f"OpenFOAM 执行失败: {error_msg}"


# =============================================================================
# Progress Tracking
# =============================================================================

class ProgressTracker:
    """进度跟踪器

    用于长时间运行的操作的进度报告。
    """

    def __init__(
        self,
        operation_id: str,
        total_steps: int,
        operation_name: Optional[str] = None,
    ):
        self.operation_id = operation_id
        self.total_steps = total_steps
        self.current_step = 0
        self.operation_name = operation_name
        self.start_time = datetime.utcnow()
        self.messages: List[str] = []

    def update(
        self,
        step: int,
        message: str,
        data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """更新进度"""
        self.current_step = step
        self.messages.append(message)

        progress = (step / self.total_steps * 100) if self.total_steps > 0 else 0

        return {
            "operation_id": self.operation_id,
            "operation_name": self.operation_name,
            "progress": round(progress, 2),
            "current_step": step,
            "total_steps": self.total_steps,
            "message": message,
            "data": data,
            "elapsed_time": (datetime.utcnow() - self.start_time).total_seconds(),
        }

    def complete(self, message: str = "操作完成") -> Dict[str, Any]:
        """标记完成"""
        return self.update(
            step=self.total_steps,
            message=message,
            data={"status": "completed"},
        )

    def fail(self, error: str) -> Dict[str, Any]:
        """标记失败"""
        return self.update(
            step=self.current_step,
            message=f"操作失败: {error}",
            data={"status": "failed", "error": error},
        )


# =============================================================================
# Contextual Help
# =============================================================================

class HelpProvider:
    """帮助信息提供器

    为不同的操作提供上下文相关的帮助信息。
    """

    HELP_TOPICS = {
        "case_creation": {
            "title": "创建案例",
            "description": "创建一个新的 CFD 分析案例",
            "fields": {
                "name": "案例名称，唯一标识符",
                "description": "案例描述，详细说明",
                "solver": "求解器类型，如 simpleFoam, pimpleFoam",
                "mesh_type": "网格类型",
            },
            "examples": [
                {
                    "name": "wing_simulation",
                    "description": "机翼气动分析",
                    "solver": "simpleFoam",
                }
            ],
        },
        "mesh_generation": {
            "title": "网格生成",
            "description": "为几何体生成计算网格",
            "parameters": {
                "min_cell_size": "最小网格尺寸",
                "max_cell_size": "最大网格尺寸",
                "refinement_levels": "加密级别",
            },
        },
        "solver_settings": {
            "title": "求解器设置",
            "description": "配置求解器参数",
            "common_parameters": {
                "deltaT": "时间步长",
                "endTime": "结束时间",
                "writeInterval": "输出间隔",
                "tolerances": "收敛容差",
            },
        },
    }

    @classmethod
    def get_help(cls, topic: str) -> Optional[Dict[str, Any]]:
        """获取帮助信息"""
        return cls.HELP_TOPICS.get(topic)

    @classmethod
    def list_topics(cls) -> List[str]:
        """列出所有帮助主题"""
        return list(cls.HELP_TOPICS.keys())

    @classmethod
    def add_help(cls, topic: str, help_data: Dict[str, Any]) -> None:
        """添加帮助信息"""
        cls.HELP_TOPICS[topic] = help_data
