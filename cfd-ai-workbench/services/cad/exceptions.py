"""
CAD 处理专用异常类

定义 CAD 文件处理过程中的各类错误，提供结构化的错误信息。
"""

from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum

from core.errors.handler import CFDException


class CADSeverity(Enum):
    """CAD 错误严重程度"""
    INFO = "info"  # 信息性，不影响处理
    WARNING = "warning"  # 警告，可能影响质量
    ERROR = "error"  # 错误，影响处理但可恢复
    CRITICAL = "critical"  # 严重，无法处理
    FATAL = "fatal"  # 致命，系统崩溃


@dataclass
class CADLocation:
    """CAD 错误位置信息"""
    file_path: Optional[str] = None
    component_name: Optional[str] = None
    entity_id: Optional[int] = None  # 面/边/顶点 ID
    entity_type: Optional[str] = None  # "face", "edge", "vertex", "solid"
    coordinates: Optional[Tuple[float, float, float]] = None


class CADProcessingError(CFDException):
    """
    CAD 处理基础异常

    所有 CAD 相关错误的基类。
    """

    def __init__(
        self,
        message: str,
        severity: CADSeverity = CADSeverity.ERROR,
        location: Optional[CADLocation] = None,
        details: Optional[Dict[str, Any]] = None,
        recovery_hint: Optional[str] = None,
    ):
        self.severity = severity
        self.location = location or CADLocation()
        self.recovery_hint = recovery_hint

        # 构建详细错误信息
        all_details = details or {}
        if location:
            all_details.update({
                "file_path": location.file_path,
                "component": location.component_name,
                "entity_id": location.entity_id,
                "entity_type": location.entity_type,
            })

        super().__init__(
            message=message,
            code=self._get_error_code(),
            status_code=self._get_status_code(),
            details=all_details,
        )

    def _get_error_code(self) -> str:
        return "CAD_PROCESSING_ERROR"

    def _get_status_code(self) -> int:
        if self.severity in [CADSeverity.CRITICAL, CADSeverity.FATAL]:
            return 500
        elif self.severity == CADSeverity.ERROR:
            return 422
        elif self.severity == CADSeverity.WARNING:
            return 200  # 警告但可继续
        return 200


class FileFormatError(CADProcessingError):
    """
    文件格式错误

    当 CAD 文件格式不支持、损坏或版本不兼容时抛出。
    """

    def __init__(
        self,
        message: str,
        file_path: Optional[str] = None,
        detected_format: Optional[str] = None,
        supported_formats: Optional[List[str]] = None,
        severity: CADSeverity = CADSeverity.ERROR,
    ):
        self.detected_format = detected_format
        self.supported_formats = supported_formats or [".step", ".stp", ".iges", ".igs", ".brep"]

        details = {
            "detected_format": detected_format,
            "supported_formats": self.supported_formats,
        }

        recovery_hint = f"请使用支持的格式: {', '.join(self.supported_formats)}"

        super().__init__(
            message=message,
            severity=severity,
            location=CADLocation(file_path=file_path),
            details=details,
            recovery_hint=recovery_hint,
        )

    def _get_error_code(self) -> str:
        return "CAD_FILE_FORMAT_ERROR"


class FileCorruptionError(CADProcessingError):
    """
    文件损坏错误

    当 CAD 文件内容损坏、不完整或无法解析时抛出。
    """

    def __init__(
        self,
        message: str,
        file_path: Optional[str] = None,
        corruption_type: Optional[str] = None,  # "header", "geometry", "topology"
        byte_offset: Optional[int] = None,
        severity: CADSeverity = CADSeverity.CRITICAL,
    ):
        self.corruption_type = corruption_type
        self.byte_offset = byte_offset

        details = {
            "corruption_type": corruption_type,
            "byte_offset": byte_offset,
        }

        recovery_hint = "尝试重新导出文件，或使用 CAD 软件修复后重试"

        super().__init__(
            message=message,
            severity=severity,
            location=CADLocation(file_path=file_path),
            details=details,
            recovery_hint=recovery_hint,
        )

    def _get_error_code(self) -> str:
        return "CAD_FILE_CORRUPTION"


class GeometryCorruptionError(CADProcessingError):
    """
    几何损坏错误

    当几何体存在拓扑问题、几何缺陷或不一致性时抛出。
    """

    def __init__(
        self,
        message: str,
        corruption_type: str,  # "non_manifold", "self_intersection", "gap", "degenerate"
        location: Optional[CADLocation] = None,
        affected_entities: Optional[List[int]] = None,
        severity: CADSeverity = CADSeverity.ERROR,
    ):
        self.corruption_type = corruption_type
        self.affected_entities = affected_entities or []

        details = {
            "corruption_type": corruption_type,
            "affected_entities": affected_entities,
            "affected_count": len(affected_entities) if affected_entities else 0,
        }

        # 根据损坏类型提供恢复建议
        recovery_hints = {
            "non_manifold": "尝试缝合自由边或重建拓扑",
            "self_intersection": "尝试修复自相交或简化几何",
            "gap": "尝试调整容差并重新缝合",
            "degenerate": "尝试移除退化面或重建",
        }
        recovery_hint = recovery_hints.get(corruption_type, "使用几何修复工具处理")

        super().__init__(
            message=message,
            severity=severity,
            location=location,
            details=details,
            recovery_hint=recovery_hint,
        )

    def _get_error_code(self) -> str:
        return "CAD_GEOMETRY_CORRUPTION"


class TopologyError(CADProcessingError):
    """
    拓扑错误

    当拓扑结构无效或不一致时抛出。
    """

    def __init__(
        self,
        message: str,
        topology_type: str,  # "open_wire", "dangling_edge", "isolated_vertex"
        location: Optional[CADLocation] = None,
        expected_count: Optional[int] = None,
        actual_count: Optional[int] = None,
        severity: CADSeverity = CADSeverity.ERROR,
    ):
        self.topology_type = topology_type
        self.expected_count = expected_count
        self.actual_count = actual_count

        details = {
            "topology_type": topology_type,
            "expected_count": expected_count,
            "actual_count": actual_count,
        }

        recovery_hint = "运行拓扑修复工具重建有效拓扑结构"

        super().__init__(
            message=message,
            severity=severity,
            location=location,
            details=details,
            recovery_hint=recovery_hint,
        )

    def _get_error_code(self) -> str:
        return "CAD_TOPOLOGY_ERROR"


class RecognitionError(CADProcessingError):
    """
    识别错误

    当组件识别失败或置信度过低时抛出。
    """

    def __init__(
        self,
        message: str,
        recognition_type: str,  # "component", "control_surface", "boundary"
        location: Optional[CADLocation] = None,
        confidence: Optional[float] = None,
        threshold: Optional[float] = None,
        alternatives: Optional[List[str]] = None,
        severity: CADSeverity = CADSeverity.WARNING,
    ):
        self.recognition_type = recognition_type
        self.confidence = confidence
        self.threshold = threshold
        self.alternatives = alternatives or []

        details = {
            "recognition_type": recognition_type,
            "confidence": confidence,
            "threshold": threshold,
            "alternatives": alternatives,
        }

        recovery_hint = "尝试调整识别参数或使用人工标注"

        super().__init__(
            message=message,
            severity=severity,
            location=location,
            details=details,
            recovery_hint=recovery_hint,
        )

    def _get_error_code(self) -> str:
        return "CAD_RECOGNITION_ERROR"


class MemoryLimitError(CADProcessingError):
    """
    内存限制错误

    当处理大型 CAD 文件时内存不足时抛出。
    """

    def __init__(
        self,
        message: str,
        file_path: Optional[str] = None,
        required_memory: Optional[int] = None,  # bytes
        available_memory: Optional[int] = None,  # bytes
        face_count: Optional[int] = None,
        severity: CADSeverity = CADSeverity.CRITICAL,
    ):
        self.required_memory = required_memory
        self.available_memory = available_memory
        self.face_count = face_count

        details = {
            "required_memory_mb": (required_memory or 0) // (1024 * 1024),
            "available_memory_mb": (available_memory or 0) // (1024 * 1024),
            "face_count": face_count,
        }

        recovery_hint = "尝试启用分块处理模式或增加系统内存"

        super().__init__(
            message=message,
            severity=severity,
            location=CADLocation(file_path=file_path),
            details=details,
            recovery_hint=recovery_hint,
        )

    def _get_error_code(self) -> str:
        return "CAD_MEMORY_LIMIT"


class TimeoutError(CADProcessingError):
    """
    超时错误

    当 CAD 处理时间过长时抛出。
    """

    def __init__(
        self,
        message: str,
        operation: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        elapsed_seconds: Optional[float] = None,
        progress: Optional[float] = None,  # 0-1
        severity: CADSeverity = CADSeverity.ERROR,
    ):
        self.operation = operation
        self.timeout_seconds = timeout_seconds
        self.elapsed_seconds = elapsed_seconds
        self.progress = progress

        details = {
            "operation": operation,
            "timeout_seconds": timeout_seconds,
            "elapsed_seconds": elapsed_seconds,
            "progress_percent": (progress or 0) * 100,
        }

        recovery_hint = "尝试增加超时时间或启用分块处理"

        super().__init__(
            message=message,
            severity=severity,
            details=details,
            recovery_hint=recovery_hint,
        )

    def _get_error_code(self) -> str:
        return "CAD_TIMEOUT"


class ValidationError(CADProcessingError):
    """
    验证错误

    当 CAD 几何验证失败时抛出。
    """

    def __init__(
        self,
        message: str,
        validation_type: str,  # "geometry", "tolerance", "quality"
        location: Optional[CADLocation] = None,
        validation_rule: Optional[str] = None,
        actual_value: Optional[Any] = None,
        expected_range: Optional[Tuple[Any, Any]] = None,
        severity: CADSeverity = CADSeverity.ERROR,
    ):
        self.validation_type = validation_type
        self.validation_rule = validation_rule
        self.actual_value = actual_value
        self.expected_range = expected_range

        details = {
            "validation_type": validation_type,
            "validation_rule": validation_rule,
            "actual_value": str(actual_value),
            "expected_range": str(expected_range) if expected_range else None,
        }

        recovery_hint = "修复几何问题或调整验证参数"

        super().__init__(
            message=message,
            severity=severity,
            location=location,
            details=details,
            recovery_hint=recovery_hint,
        )

    def _get_error_code(self) -> str:
        return "CAD_VALIDATION_ERROR"


# ============================================================================
# CAD 错误集合
# ============================================================================

@dataclass
class CADErrorSummary:
    """CAD 错误汇总"""
    file_path: str
    total_errors: int = 0
    errors_by_severity: Dict[CADSeverity, int] = field(default_factory=dict)
    errors_by_type: Dict[str, int] = field(default_factory=dict)
    errors: List[CADProcessingError] = field(default_factory=list)
    timestamp: datetime = field(default_factory=datetime.utcnow)

    def add_error(self, error: CADProcessingError):
        """添加错误"""
        self.total_errors += 1
        self.errors_by_severity[error.severity] = \
            self.errors_by_severity.get(error.severity, 0) + 1
        self.errors_by_type[error._get_error_code()] = \
            self.errors_by_type.get(error._get_error_code(), 0) + 1
        self.errors.append(error)

    def get_highest_severity(self) -> CADSeverity:
        """获取最高严重程度"""
        for severity in [CADSeverity.FATAL, CADSeverity.CRITICAL,
                        CADSeverity.ERROR, CADSeverity.WARNING,
                        CADSeverity.INFO]:
            if self.errors_by_severity.get(severity, 0) > 0:
                return severity
        return CADSeverity.INFO

    def is_recoverable(self) -> bool:
        """是否可恢复"""
        highest = self.get_highest_severity()
        return highest not in [CADSeverity.FATAL, CADSeverity.CRITICAL]

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "file_path": self.file_path,
            "total_errors": self.total_errors,
            "highest_severity": self.get_highest_severity().value,
            "is_recoverable": self.is_recoverable(),
            "errors_by_severity": {
                s.value: c for s, c in self.errors_by_severity.items()
            },
            "errors_by_type": self.errors_by_type,
            "timestamp": self.timestamp.isoformat(),
        }
