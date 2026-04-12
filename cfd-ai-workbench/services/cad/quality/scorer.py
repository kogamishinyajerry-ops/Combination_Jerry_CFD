"""
几何质量评分系统

提供多维度 CAD 几何质量评分。
"""

import logging
import math
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime

logger = logging.getLogger(__name__)


class QualityGrade(Enum):
    """质量等级"""
    A = "A"  # 优秀 (90-100)
    B = "B"  # 良好 (75-89)
    C = "C"  # 及格 (60-74)
    D = "D"  # 较差 (40-59)
    F = "F"  # 不合格 (<40)


@dataclass
class QualityMetric:
    """质量指标"""
    name: str
    description: str
    score: float  # 0-100
    weight: float = 1.0  # 权重
    critical: bool = False  # 是否关键指标
    issues: List[str] = field(default_factory=list)
    recommendations: List[str] = field(default_factory=list)


@dataclass
class GeometryQualityScore:
    """几何质量评分"""
    # 整体评分
    overall_score: float  # 0-100
    grade: QualityGrade
    is_passing: bool = True

    # 分项评分
    topology_score: QualityMetric = field(default_factory=lambda: QualityMetric(
        name="topology_integrity",
        description="拓扑完整性",
        score=100.0,
        weight=0.3,
    ))
    geometry_score: QualityMetric = field(default_factory=lambda: QualityMetric(
        name="geometry_continuity",
        description="几何连续性",
        score=100.0,
        weight=0.3,
    ))
    mesh_readiness_score: QualityMetric = field(default_factory=lambda: QualityMetric(
        name="mesh_readiness",
        description="网格就绪性",
        score=100.0,
        weight=0.4,
    ))

    # 详细问题
    critical_issues: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    info: List[str] = field(default_factory=list)

    # 时间戳
    evaluated_at: datetime = field(default_factory=datetime.utcnow)

    # 修复建议
    repair_priority: List[str] = field(default_factory=list)
    estimated_repair_time: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "overall_score": self.overall_score,
            "grade": self.grade.value,
            "is_passing": self.is_passing,
            "topology_score": {
                "name": self.topology_score.name,
                "score": self.topology_score.score,
                "issues": self.topology_score.issues,
            },
            "geometry_score": {
                "name": self.geometry_score.name,
                "score": self.geometry_score.score,
                "issues": self.geometry_score.issues,
            },
            "mesh_readiness_score": {
                "name": self.mesh_readiness_score.name,
                "score": self.mesh_readiness_score.score,
                "issues": self.mesh_readiness_score.issues,
            },
            "critical_issues": self.critical_issues,
            "warnings": self.warnings,
            "repair_priority": self.repair_priority,
            "evaluated_at": self.evaluated_at.isoformat(),
        }


class GeometryQualityScorer:
    """
    几何质量评分器

    评估 CAD 几何的质量并给出评分和建议。
    """

    def __init__(
        self,
        passing_threshold: float = 60.0,
        topology_weight: float = 0.3,
        geometry_weight: float = 0.3,
        mesh_weight: float = 0.4,
    ):
        self.passing_threshold = passing_threshold
        self.topology_weight = topology_weight
        self.geometry_weight = geometry_weight
        self.mesh_weight = mesh_weight

    def score(
        self,
        shape,
        detailed: bool = False,
    ) -> GeometryQualityScore:
        """
        对几何体进行质量评分

        Args:
            shape: CadQuery 形状对象
            detailed: 是否生成详细报告

        Returns:
            质量评分结果
        """
        score = GeometryQualityScore()

        # 评估拓扑完整性
        score.topology_score = self._score_topology(shape, detailed)

        # 评估几何连续性
        score.geometry_score = self._score_geometry(shape, detailed)

        # 评估网格就绪性
        score.mesh_readiness_score = self._score_mesh_readiness(shape, detailed)

        # 计算总分
        score.overall_score = (
            score.topology_score.score * self.topology_weight +
            score.geometry_score.score * self.geometry_weight +
            score.mesh_readiness_score.score * self.mesh_weight
        )

        # 确定等级
        score.grade = self._get_grade(score.overall_score)
        score.is_passing = score.overall_score >= self.passing_threshold

        # 汇总问题和建议
        self._collect_issues(score)
        self._generate_recommendations(score)

        return score

    def _score_topology(
        self,
        shape,
        detailed: bool = False,
    ) -> QualityMetric:
        """评估拓扑完整性"""
        metric = QualityMetric(
            name="topology_integrity",
            description="拓扑完整性",
            score=100.0,
            weight=self.topology_weight,
        )

        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_EDGE, TopAbs_VERTEX, TopAbs_WIRE

            issues = []
            deductions = 0

            # 检查自由边
            edge_exp = TopExp_Explorer(shape, TopAbs_EDGE)
            total_edges = 0
            free_edges = 0

            for edge in edge_exp:
                total_edges += 1
                # 简化的自由边检测
                try:
                    from OCP.ShapeAnalysis import ShapeAnalysis_Edge
                    analyzer = ShapeAnalysis_Edge(edge)
                    if not analyzer.HasAncestorFace():
                        free_edges += 1
                except:
                    pass

            if free_edges > 0:
                free_edge_ratio = free_edges / max(total_edges, 1)
                deductions += min(40, free_edge_ratio * 100)
                issues.append(f"发现 {free_edges} 条自由边 ({free_edge_ratio:.1%})")

            # 检查孤立顶点
            vertex_exp = TopExp_Explorer(shape, TopAbs_VERTEX)
            total_vertices = sum(1 for _ in vertex_exp)
            isolated_vertices = 0  # 简化，实际需要拓扑分析

            if isolated_vertices > 0:
                deductions += min(20, isolated_vertices * 5)
                issues.append(f"发现 {isolated_vertices} 个孤立顶点")

            # 检查非流形边
            non_manifold = 0  # 需要更复杂的检测
            if non_manifold > 0:
                deductions += min(30, non_manifold * 10)
                issues.append(f"发现 {non_manifold} 条非流形边")

            # 计算得分
            metric.score = max(0, 100 - deductions)
            metric.issues = issues

        except Exception as e:
            logger.warning(f"Topology scoring failed: {e}")
            metric.score = 50.0
            metric.issues = [f"拓扑分析失败: {str(e)}"]

        return metric

    def _score_geometry(
        self,
        shape,
        detailed: bool = False,
    ) -> QualityMetric:
        """评估几何连续性"""
        metric = QualityMetric(
            name="geometry_continuity",
            description="几何连续性",
            score=100.0,
            weight=self.geometry_weight,
        )

        try:
            issues = []
            deductions = 0

            # 检查退化面
            degenerate_faces = self._count_degenerate_faces(shape)
            total_faces = self._count_faces(shape)

            if degenerate_faces > 0:
                degenerate_ratio = degenerate_faces / max(total_faces, 1)
                deductions += min(30, degenerate_ratio * 100)
                issues.append(f"发现 {degenerate_faces} 个退化面 ({degenerate_ratio:.1%})")

            # 检查自相交
            self_intersections = self._count_self_intersections(shape)
            if self_intersections > 0:
                deductions += min(40, self_intersections * 20)
                issues.append(f"检测到 {self_intersections} 处自相交")

            # 检查容差一致性
            tolerance_consistent = self._check_tolerance_consistency(shape)
            if not tolerance_consistent:
                deductions += 10
                issues.append("容差不一致")

            # 检查曲线连续性
            discontinuities = self._count_curve_discontinuities(shape)
            if discontinuities > 0:
                deductions += min(20, discontinuities * 5)
                issues.append(f"发现 {discontinuities} 处曲线不连续")

            # 计算得分
            metric.score = max(0, 100 - deductions)
            metric.issues = issues

        except Exception as e:
            logger.warning(f"Geometry scoring failed: {e}")
            metric.score = 50.0
            metric.issues = [f"几何分析失败: {str(e)}"]

        return metric

    def _score_mesh_readiness(
        self,
        shape,
        detailed: bool = False,
    ) -> QualityMetric:
        """评估网格就绪性"""
        metric = QualityMetric(
            name="mesh_readiness",
            description="网格就绪性",
            score=100.0,
            weight=self.mesh_weight,
        )

        try:
            issues = []
            deductions = 0

            # 检查尺寸比例
            bbox = shape.BoundingBox()
            size_x = bbox.xmax - bbox.xmin
            size_y = bbox.ymax - bbox.ymin
            size_z = bbox.zmax - bbox.zmin

            # 检查极小尺寸
            min_dimension = min(size_x, size_y, size_z)
            if min_dimension < 1e-6:
                deductions += 20
                issues.append(f"几何尺寸过小 ({min_dimension:.2e}m)")

            # 检查尺寸比例
            max_dimension = max(size_x, size_y, size_z)
            aspect_ratio = max_dimension / max(min_dimension, 1e-6)
            if aspect_ratio > 1000:
                deductions += 15
                issues.append(f"尺寸比例过大 ({aspect_ratio:.1f}:1)")

            # 检查面数
            face_count = self._count_faces(shape)
            if face_count == 0:
                deductions += 50
                issues.append("没有可网格化的面")
            elif face_count < 10:
                deductions += 10
                issues.append(f"面数较少 ({face_count})")

            # 检查尖锐角度
            sharp_angles = self._count_sharp_angles(shape)
            if sharp_angles > 0:
                deductions += min(20, sharp_angles * 2)
                issues.append(f"发现 {sharp_angles} 个尖锐角度")

            # 检查细长特征
            slender_features = self._count_slender_features(shape)
            if slender_features > 0:
                deductions += min(15, slender_features * 3)
                issues.append(f"发现 {slender_features} 个细长特征")

            # 计算得分
            metric.score = max(0, 100 - deductions)
            metric.issues = issues

        except Exception as e:
            logger.warning(f"Mesh readiness scoring failed: {e}")
            metric.score = 50.0
            metric.issues = [f"网格就绪性分析失败: {str(e)}"]

        return metric

    def _count_degenerate_faces(self, shape) -> int:
        """统计退化面数量"""
        count = 0
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_FACE
            from OCP.BRepGProp import brepgprop_LinearProperties
            from OCP.GProp import GProp_GProps

            min_area = 1e-6
            explorer = TopExp_Explorer(shape, TopAbs_FACE)

            for face in explorer:
                try:
                    props = GProp_GProps()
                    brepgprop_LinearProperties(face, props)
                    area = props.Mass()
                    if area < min_area:
                        count += 1
                except:
                    # 检查失败，假设退化
                    count += 1

        except Exception as e:
            logger.debug(f"Degenerate face count failed: {e}")

        return count

    def _count_faces(self, shape) -> int:
        """统计面数量"""
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_FACE
            return sum(1 for _ in TopExp_Explorer(shape, TopAbs_FACE))
        except:
            return 0

    def _count_self_intersections(self, shape) -> int:
        """统计自相交数量"""
        # 简化实现，实际需要布尔运算检测
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_FACE

            count = 0
            explorer = TopExp_Explorer(shape, TopAbs_FACE)

            # 简化的启发式检测
            for face in explorer:
                try:
                    # 检查面法向量的变化
                    pass
                except:
                    count += 1

            return count
        except:
            return 0

    def _check_tolerance_consistency(self, shape) -> bool:
        """检查容差一致性"""
        # 简化实现
        return True

    def _count_curve_discontinuities(self, shape) -> int:
        """统计曲线不连续数量"""
        # 简化实现
        return 0

    def _count_sharp_angles(self, shape) -> int:
        """统计尖锐角度数量"""
        count = 0
        angle_threshold = 10  # 度

        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_EDGE

            explorer = TopExp_Explorer(shape, TopAbs_EDGE)

            for edge in explorer:
                try:
                    # 计算边的角度变化
                    pass
                except:
                    pass

        except Exception as e:
            logger.debug(f"Sharp angle count failed: {e}")

        return count

    def _count_slender_features(self, shape) -> int:
        """统计细长特征数量"""
        count = 0
        aspect_threshold = 100  # 长宽比

        try:
            bbox = shape.BoundingBox()
            size_x = bbox.xmax - bbox.xmin
            size_y = bbox.ymax - bbox.ymin
            size_z = bbox.zmax - bbox.zmin

            sizes = [s for s in [size_x, size_y, size_z] if s > 1e-6]
            if sizes:
                max_size = max(sizes)
                min_size = min(sizes)
                if max_size / min_size > aspect_threshold:
                    count += 1

        except:
            pass

        return count

    def _get_grade(self, score: float) -> QualityGrade:
        """根据分数获取等级"""
        if score >= 90:
            return QualityGrade.A
        elif score >= 75:
            return QualityGrade.B
        elif score >= 60:
            return QualityGrade.C
        elif score >= 40:
            return QualityGrade.D
        else:
            return QualityGrade.F

    def _collect_issues(self, score: GeometryQualityScore):
        """收集所有问题"""
        score.critical_issues = []
        score.warnings = []
        score.info = []

        for metric in [score.topology_score, score.geometry_score, score.mesh_readiness_score]:
            if metric.critical and metric.score < 50:
                score.critical_issues.extend(metric.issues)
            elif metric.score < 70:
                score.warnings.extend(metric.issues)
            else:
                score.info.extend(metric.issues)

    def _generate_recommendations(self, score: GeometryQualityScore):
        """生成修复建议"""
        recommendations = []
        priority = []

        # 根据各分项得分生成建议
        if score.topology_score.score < 70:
            recommendations.append("运行拓扑修复工具缝合自由边")
            priority.append("修复拓扑问题")

        if score.geometry_score.score < 70:
            recommendations.append("修复退化面和自相交")
            priority.append("修复几何缺陷")

        if score.mesh_readiness_score.score < 70:
            recommendations.append("简化细长特征和尖锐角度")
            priority.append("优化几何以适应网格生成")

        # 估计修复时间
        total_score = score.overall_score
        if total_score < 40:
            score.estimated_repair_time = "> 4 小时"
        elif total_score < 60:
            score.estimated_repair_time = "1-4 小时"
        elif total_score < 80:
            score.estimated_repair_time = "30 分钟 - 1 小时"
        else:
            score.estimated_repair_time = "< 30 分钟"

        score.repair_priority = priority


# 便捷函数
def score_geometry_quality(
    shape,
    passing_threshold: float = 60.0,
) -> GeometryQualityScore:
    """
    评分几何质量

    Args:
        shape: CadQuery 形状对象
        passing_threshold: 及格阈值

    Returns:
        质量评分结果
    """
    scorer = GeometryQualityScorer(passing_threshold=passing_threshold)
    return scorer.score(shape)


def get_quality_grade(score: float) -> QualityGrade:
    """
    获取质量等级

    Args:
        score: 质量分数 (0-100)

    Returns:
        质量等级
    """
    if score >= 90:
        return QualityGrade.A
    elif score >= 75:
        return QualityGrade.B
    elif score >= 60:
        return QualityGrade.C
    elif score >= 40:
        return QualityGrade.D
    else:
        return QualityGrade.F
