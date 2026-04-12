"""
CAD 诊断报告系统

提供详细的 CAD 文件和几何诊断功能。
"""

import os
import logging
import hashlib
import time
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from enum import Enum

from .exceptions import CADSeverity, CADErrorSummary

logger = logging.getLogger(__name__)


class DiagnosticLevel(Enum):
    """诊断级别"""
    BASIC = "basic"  # 基础信息
    STANDARD = "standard"  # 标准诊断
    COMPREHENSIVE = "comprehensive"  # 全面诊断
    DEEP = "deep"  # 深度分析


@dataclass
class FileDiagnostics:
    """文件级诊断"""
    # 基本信息
    file_path: str
    file_exists: bool = False
    file_size: int = 0
    file_size_mb: float = 0.0
    file_hash: Optional[str] = None

    # 格式信息
    format_detected: Optional[str] = None
    format_valid: bool = False
    version: Optional[str] = None

    # 编码信息
    encoding: Optional[str] = None
    line_ending: str = "unknown"  # "lf", "crlf", "cr"

    # 内容信息
    line_count: int = 0
    header_lines: List[str] = field(default_factory=list)

    # 问题检测
    has_bom: bool = False
    has_control_chars: bool = False
    has_mixed_line_endings: bool = False

    # 诊断时间
    scan_time: float = 0.0
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class GeometryDiagnostics:
    """几何级诊断"""
    valid: bool = True
    solids_count: int = 0
    faces_count: int = 0
    edges_count: int = 0
    vertices_count: int = 0

    # 拓扑问题
    has_open_wires: bool = False
    has_dangling_edges: int = 0
    has_isolated_vertices: int = 0
    has_non_manifold_edges: int = 0
    has_non_manifold_vertices: int = 0

    # 几何问题
    has_degenerate_faces: int = 0
    has_self_intersections: int = 0
    has_gaps: int = 0
    tolerance_issues: int = 0

    # 质量指标
    tolerance_min: float = 0.0
    tolerance_max: float = 0.0
    tolerance_consistent: bool = True

    # 边界框
    bounding_box: Optional[Tuple[float, float, float,
                             float, float, float]] = None
    volume: float = 0.0
    surface_area: float = 0.0

    # 诊断时间
    analysis_time: float = 0.0
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class ProcessingDiagnostics:
    """处理级诊断"""
    operation_name: str = ""
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    duration: float = 0.0

    # 内存使用
    memory_mb_peak: float = 0.0
    memory_mb_current: float = 0.0

    # 性能指标
    faces_per_second: float = 0.0
    bottleneck_stage: Optional[str] = None

    # 资源使用
    cpu_percent: float = 0.0
    disk_io_read: int = 0
    disk_io_write: int = 0

    # 超时风险
    timeout_risk: str = "low"  # "low", "medium", "high"

    # 建议
    recommendations: List[str] = field(default_factory=list)

    # 错误汇总
    error_summary: Optional[CADErrorSummary] = None


@dataclass
class CADDiagnosticReport:
    """CAD 诊断报告"""
    file_path: str
    report_id: str = field(default_factory=lambda: f"diag-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}")

    # 各级诊断
    file_diagnostics: Optional[FileDiagnostics] = None
    geometry_diagnostics: Optional[GeometryDiagnostics] = None
    processing_diagnostics: Optional[ProcessingDiagnostics] = None

    # 整体评估
    overall_status: str = "unknown"  # "healthy", "warning", "error", "critical"
    overall_quality: str = "F"  # "A", "B", "C", "D", "F"
    is_processable: bool = True

    # 问题列表
    critical_issues: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    info: List[str] = field(default_factory=list)

    # 修复建议
    repair_suggestions: List[str] = field(default_factory=list)

    # 元数据
    timestamp: datetime = field(default_factory=datetime.utcnow)
    diagnostic_version: str = "1.0"

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        result = {
            "report_id": self.report_id,
            "file_path": self.file_path,
            "overall_status": self.overall_status,
            "overall_quality": self.overall_quality,
            "is_processable": self.is_processable,
            "critical_issues": self.critical_issues,
            "warnings": self.warnings,
            "info": self.info,
            "repair_suggestions": self.repair_suggestions,
            "timestamp": self.timestamp.isoformat(),
        }

        if self.file_diagnostics:
            result["file_diagnostics"] = {
                "file_size_mb": self.file_diagnostics.file_size_mb,
                "format_detected": self.file_diagnostics.format_detected,
                "format_valid": self.file_diagnostics.format_valid,
                "scan_time": self.file_diagnostics.scan_time,
            }

        if self.geometry_diagnostics:
            result["geometry_diagnostics"] = {
                "valid": self.geometry_diagnostics.valid,
                "faces_count": self.geometry_diagnostics.faces_count,
                "has_open_wires": self.geometry_diagnostics.has_open_wires,
                "has_degenerate_faces": self.geometry_diagnostics.has_degenerate_faces,
                "tolerance_consistent": self.geometry_diagnostics.tolerance_consistent,
                "analysis_time": self.geometry_diagnostics.analysis_time,
            }

        if self.processing_diagnostics:
            result["processing_diagnostics"] = {
                "duration": self.processing_diagnostics.duration,
                "memory_mb_peak": self.processing_diagnostics.memory_mb_peak,
                "timeout_risk": self.processing_diagnostics.timeout_risk,
                "recommendations": self.processing_diagnostics.recommendations,
            }

        return result


class CADDiagnosticEngine:
    """
    CAD 诊断引擎

    执行全面的 CAD 文件和几何诊断。
    """

    def __init__(self):
        self._diagnostic_level = DiagnosticLevel.STANDARD

    def diagnose_file(
        self,
        file_path: str,
        level: DiagnosticLevel = DiagnosticLevel.STANDARD,
    ) -> FileDiagnostics:
        """
        诊断 CAD 文件

        Args:
            file_path: 文件路径
            level: 诊断级别

        Returns:
            文件诊断结果
        """
        start_time = time.time()
        path = Path(file_path)

        diagnostics = FileDiagnostics(file_path=file_path)

        # 基本信息
        diagnostics.file_exists = path.exists()
        if not diagnostics.file_exists:
            return diagnostics

        diagnostics.file_size = path.stat().st_size
        diagnostics.file_size_mb = diagnostics.file_size / (1024 * 1024)

        # 计算文件哈希
        if level in [DiagnosticLevel.COMPREHENSIVE, DiagnosticLevel.DEEP]:
            diagnostics.file_hash = self._calculate_file_hash(path)

        # 格式检测
        diagnostics.format_detected = self._detect_format(path)
        diagnostics.format_valid = self._validate_format(path, diagnostics.format_detected)

        # 内容扫描
        if level != DiagnosticLevel.BASIC:
            self._scan_file_content(path, diagnostics)

        diagnostics.scan_time = time.time() - start_time

        return diagnostics

    def diagnose_geometry(
        self,
        shape,
        level: DiagnosticLevel = DiagnosticLevel.STANDARD,
    ) -> GeometryDiagnostics:
        """
        诊断几何体

        Args:
            shape: CadQuery 形状对象
            level: 诊断级别

        Returns:
            几何诊断结果
        """
        start_time = time.time()
        diagnostics = GeometryDiagnostics()

        try:
            # 基本统计
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_SOLID, TopAbs_FACE, TopAbs_EDGE, TopAbs_VERTEX

            # 统计实体数
            solid_exp = TopExp_Explorer(shape, TopAbs_SOLID)
            diagnostics.solids_count = sum(1 for _ in solid_exp)

            # 统计面数
            face_exp = TopExp_Explorer(shape, TopAbs_FACE)
            diagnostics.faces_count = sum(1 for _ in face_exp)

            # 统计边数
            edge_exp = TopExp_Explorer(shape, TopAbs_EDGE)
            diagnostics.edges_count = sum(1 for _ in edge_exp)

            # 统计顶点数
            vertex_exp = TopExp_Explorer(shape, TopAbs_VERTEX)
            diagnostics.vertices_count = sum(1 for _ in vertex_exp)

            # 边界框
            bbox = shape.BoundingBox()
            diagnostics.bounding_box = (
                bbox.xmin, bbox.ymin, bbox.zmin,
                bbox.xmax, bbox.ymax, bbox.zmax,
            )

            # 体积和面积
            diagnostics.volume = shape.Volume()
            diagnostics.surface_area = shape.Area()

            # 拓扑问题检测
            if level != DiagnosticLevel.BASIC:
                self._detect_topology_issues(shape, diagnostics)

            # 几何问题检测
            if level in [DiagnosticLevel.COMPREHENSIVE, DiagnosticLevel.DEEP]:
                self._detect_geometry_issues(shape, diagnostics)

            # 验证有效性
            diagnostics.valid = self._validate_geometry(diagnostics)

        except Exception as e:
            logger.error(f"Geometry diagnostics failed: {e}")
            diagnostics.valid = False

        diagnostics.analysis_time = time.time() - start_time
        return diagnostics

    def create_report(
        self,
        file_path: str,
        shape=None,
        level: DiagnosticLevel = DiagnosticLevel.STANDARD,
    ) -> CADDiagnosticReport:
        """
        创建完整的诊断报告

        Args:
            file_path: 文件路径
            shape: CadQuery 形状对象
            level: 诊断级别

        Returns:
            完整诊断报告
        """
        report = CADDiagnosticReport(file_path=file_path)

        # 文件诊断
        report.file_diagnostics = self.diagnose_file(file_path, level)

        # 几何诊断（如果提供了形状）
        if shape is not None:
            report.geometry_diagnostics = self.diagnose_geometry(shape, level)

        # 处理诊断（占位）
        report.processing_diagnostics = ProcessingDiagnostics(
            operation_name="diagnosis",
            start_time=datetime.utcnow(),
        )

        # 综合评估
        self._evaluate_overall_status(report)

        # 生成建议
        self._generate_recommendations(report)

        return report

    def _calculate_file_hash(self, path: Path) -> str:
        """计算文件哈希"""
        hash_md5 = hashlib.md5()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()

    def _detect_format(self, path: Path) -> Optional[str]:
        """检测文件格式"""
        suffix = path.suffix.lower()
        format_map = {
            ".step": "STEP",
            ".stp": "STEP",
            ".iges": "IGES",
            ".igs": "IGES",
            ".brep": "BREP",
            ".stl": "STL",
        }
        return format_map.get(suffix)

    def _validate_format(self, path: Path, format_type: Optional[str]) -> bool:
        """验证文件格式"""
        if format_type is None:
            return False

        # 基本验证：检查文件头
        if format_type == "STEP":
            try:
                with open(path, "r", errors="ignore") as f:
                    header = f.read(100)
                    return "ISO-10303" in header or "STEP" in header.upper()
            except:
                return False

        elif format_type == "IGES":
            try:
                with open(path, "r", errors="ignore") as f:
                    header = f.read(100)
                    return "IGES" in header.upper()
            except:
                return False

        return True  # 假设有效

    def _scan_file_content(self, path: Path, diagnostics: FileDiagnostics):
        """扫描文件内容"""
        try:
            with open(path, "rb") as f:
                # 检查 BOM
                bom = f.read(3)
                diagnostics.has_bom = bom == b'\xef\xbb\xbf'

                # 重置并读取内容
                f.seek(0)
                lines = f.readlines()

                diagnostics.line_count = len(lines)

                # 检查前几行作为头
                diagnostics.header_lines = [
                    line.decode("utf-8", errors="ignore").strip()
                    for line in lines[:5]
                ]

        except Exception as e:
            logger.warning(f"File content scan failed: {e}")

    def _detect_topology_issues(self, shape, diagnostics: GeometryDiagnostics):
        """检测拓扑问题"""
        try:
            from OCP.ShapeAnalysis import ShapeAnalysis_FreeBoundProperties
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_EDGE

            # 检测自由边
            edge_exp = TopExp_Explorer(shape, TopAbs_EDGE)
            for edge in edge_exp:
                # 简化检测：实际需要更复杂的拓扑分析
                pass

        except Exception as e:
            logger.debug(f"Topology detection skipped: {e}")

    def _detect_geometry_issues(self, shape, diagnostics: GeometryDiagnostics):
        """检测几何问题"""
        try:
            # 检测退化面（面积接近0的面）
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_FACE
            from OCP.BRepGProp import brepgprop_LinearProperties
            from OCP.GProp import GProp_GProps

            face_exp = TopExp_Explorer(shape, TopAbs_FACE)
            min_area_threshold = 1e-6

            for face in face_exp:
                props = GProp_GProps()
                try:
                    brepgprop_LinearProperties(face, props)
                    area = props.Mass()
                    if area < min_area_threshold:
                        diagnostics.has_degenerate_faces += 1
                except:
                    pass

        except Exception as e:
            logger.debug(f"Geometry issue detection skipped: {e}")

    def _validate_geometry(self, diagnostics: GeometryDiagnostics) -> bool:
        """验证几何有效性"""
        # 基本有效性检查
        if diagnostics.solids_count == 0 and diagnostics.faces_count > 100:
            # 大量面但没有实体，可能是未缝合的面
            return False

        if diagnostics.has_open_wires or diagnostics.has_dangling_edges > 0:
            return False

        return True

    def _evaluate_overall_status(self, report: CADDiagnosticReport):
        """评估整体状态"""
        score = 100

        # 文件检查
        if report.file_diagnostics:
            if not report.file_diagnostics.file_exists:
                report.overall_status = "error"
                report.is_processable = False
                return

            if not report.file_diagnostics.format_valid:
                score -= 30
                report.critical_issues.append("文件格式无效")

            if report.file_diagnostics.file_size_mb > 100:
                score -= 10
                report.warnings.append("文件较大，处理可能较慢")

        # 几何检查
        if report.geometry_diagnostics:
            geom = report.geometry_diagnostics

            if not geom.valid:
                score -= 40
                report.critical_issues.append("几何验证失败")

            if geom.has_open_wires:
                score -= 20
                report.critical_issues.append("存在自由边")

            if geom.has_dangling_edges > 0:
                score -= min(20, geom.has_dangling_edges * 2)
                report.warnings.append(f"存在 {geom.has_dangling_edges} 条悬空边")

            if geom.has_degenerate_faces > 0:
                score -= min(15, geom.has_degenerate_faces)
                report.warnings.append(f"存在 {geom.has_degenerate_faces} 个退化面")

            if not geom.tolerance_consistent:
                score -= 10
                report.info.append("容差不一致")

        # 确定质量等级
        if score >= 90:
            report.overall_quality = "A"
        elif score >= 75:
            report.overall_quality = "B"
        elif score >= 60:
            report.overall_quality = "C"
        elif score >= 40:
            report.overall_quality = "D"
        else:
            report.overall_quality = "F"

        # 确定整体状态
        if score >= 75:
            report.overall_status = "healthy"
        elif score >= 50:
            report.overall_status = "warning"
        elif score >= 25:
            report.overall_status = "error"
        else:
            report.overall_status = "critical"

        report.is_processable = report.overall_status != "critical"

    def _generate_recommendations(self, report: CADDiagnosticReport):
        """生成修复建议"""
        # 基于检测结果生成建议
        if report.file_diagnostics and not report.file_diagnostics.format_valid:
            report.repair_suggestions.append(
                "尝试使用 CAD 软件（如 SolidWorks, FreeCAD）重新导出文件"
            )

        if report.geometry_diagnostics:
            geom = report.geometry_diagnostics

            if geom.has_open_wires or geom.has_dangling_edges > 0:
                report.repair_suggestions.append(
                    "运行拓扑修复工具缝合自由边"
                )

            if geom.has_degenerate_faces > 0:
                report.repair_suggestions.append(
                    "移除或修复退化面"
                )

            if not geom.tolerance_consistent:
                report.repair_suggestions.append(
                    "统一几何容差"
                )


# 便捷函数
def diagnose_cad_file(
    file_path: str,
    level: DiagnosticLevel = DiagnosticLevel.STANDARD,
) -> CADDiagnosticReport:
    """
    诊断 CAD 文件

    Args:
        file_path: 文件路径
        level: 诊断级别

    Returns:
        诊断报告
    """
    engine = CADDiagnosticEngine()
    return engine.create_report(file_path, level=level)


def diagnose_cad_geometry(
    shape,
    level: DiagnosticLevel = DiagnosticLevel.STANDARD,
) -> GeometryDiagnostics:
    """
    诊断 CAD 几何

    Args:
        shape: CadQuery 形状对象
        level: 诊断级别

    Returns:
        几何诊断结果
    """
    engine = CADDiagnosticEngine()
    return engine.diagnose_geometry(shape, level=level)
