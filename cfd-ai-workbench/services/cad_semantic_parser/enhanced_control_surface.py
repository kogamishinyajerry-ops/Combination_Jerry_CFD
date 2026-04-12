"""
增强型控制面检测系统

提供更准确的铰链线识别、活动面分割和运动范围分析。
"""

import math
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, Set
from enum import Enum
import numpy as np

logger = logging.getLogger(__name__)


class ControlSurfaceType(Enum):
    """控制面类型"""
    # 主控制面
    AILERON = "aileron"  # 副翼
    ELEVATOR = "elevator"  # 升降舵
    RUDDER = "rudder"  # 方向舵

    # 襟翼
    FLAP = "flap"  # 襟翼
    SLAT = "slat"  # 缝翼
    SLOTTED_FLAP = "slotted_flap"  # 开缝襟翼
    FOWLER_FLAP = "fowler_flap"  # 福勒襟翼

    # 扰流板
    SPOILER = "spoiler"  # 扰流板
    AIRBRAKE = "airbrake"  # 减速板

    # 其他
    ELEVON = "elevon"  # 升降副翼
    RUDDERVATOR = "ruddervator"  # 方向升降舵


@dataclass
class HingeLine:
    """铰链线"""
    start: Tuple[float, float, float]
    end: Tuple[float, float, float]
    direction: Tuple[float, float, float]  # 单位方向向量
    length: float
    confidence: float

    # 铰链类型
    hinge_type: str = "continuous"  # "continuous", "segmented", "virtual"

    # 运动信息
    rotation_axis: Optional[Tuple[float, float, float]] = None
    motion_type: str = "rotation"  # "rotation", "translation", "compound"


@dataclass
class MotionRange:
    """运动范围"""
    min_angle: float  # 最小偏转角 (度)
    max_angle: float  # 最大偏转角 (度)
    neutral_position: float = 0.0  # 中立位置

    # 运动限制
    has_limits: bool = True
    limit_stops: Optional[List[str]] = None  # 限位装置

    # 运动速率
    max_rate: Optional[float] = None  # 最大运动速率 (度/秒)


@dataclass
class ControlSurfaceGeometry:
    """控制面几何信息"""
    area: float
    span: float
    mean_chord: float
    thickness_ratio: float

    # 相对位置
    position_on_parent: str  # "leading_edge", "trailing_edge", "tip", "root"
    chord_position: float  # 0.0 = 前缘, 1.0 = 后缘
    span_position: float  # 0.0 = 根部, 1.0 = 翼尖

    # 气动特征
    airfoil_type: Optional[str] = None
    camber: Optional[float] = None
    twist: Optional[float] = None


@dataclass
class EnhancedControlSurfaceResult:
    """增强控制面检测结果"""
    surface_id: str
    surface_type: ControlSurfaceType
    name: str
    confidence: float

    # 几何信息
    geometry: ControlSurfaceGeometry
    hinge_line: Optional[HingeLine] = None
    motion_range: Optional[MotionRange] = None

    # 父组件
    parent_component: Optional[str] = None
    parent_type: Optional[str] = None  # "wing", "stabilizer", etc.

    # 多元素信息
    is_multi_element: bool = False
    element_count: int = 1
    gap_widths: List[float] = field(default_factory=list)

    # 检测特征
    detection_features: List[str] = field(default_factory=list)
    classification_reasons: List[str] = field(default_factory=list)

    # 元数据
    metadata: Dict[str, Any] = field(default_factory=dict)


class HingeLineDetector:
    """铰链线检测器"""

    def __init__(
        self,
        min_length: float = 0.1,  # 最小铰链长度 (米)
        min_confidence: float = 0.3,  # 最小置信度
    ):
        self.min_length = min_length
        self.min_confidence = min_confidence

    def detect_hinge_lines(
        self,
        edges: List[Dict[str, Any]],
        surface_normals: Optional[np.ndarray] = None,
    ) -> List[HingeLine]:
        """
        检测铰链线

        Args:
            edges: 边列表，每个边包含起点、终点等
            surface_normals: 表面法向量（用于验证）

        Returns:
            检测到的铰链线列表
        """
        hinge_lines = []

        # 分析每条边
        for edge in edges:
            start = np.array(edge.get("start", [0, 0, 0]))
            end = np.array(edge.get("end", [0, 0, 0]))

            # 计算边属性
            length = np.linalg.norm(end - start)
            if length < self.min_length:
                continue

            direction = (end - start) / length

            # 判断是否为铰链线
            confidence = self._calculate_hinge_confidence(
                edge, length, direction, surface_normals
            )

            if confidence >= self.min_confidence:
                # 确定铰链类型
                hinge_type = self._classify_hinge_type(edge, length)

                # 计算旋转轴
                rotation_axis = self._estimate_rotation_axis(
                    start, end, direction, surface_normals
                )

                hinge_lines.append(HingeLine(
                    start=tuple(start),
                    end=tuple(end),
                    direction=tuple(direction),
                    length=length,
                    confidence=confidence,
                    hinge_type=hinge_type,
                    rotation_axis=tuple(rotation_axis) if rotation_axis is not None else None,
                ))

        return hinge_lines

    def _calculate_hinge_confidence(
        self,
        edge: Dict[str, Any],
        length: float,
        direction: np.ndarray,
        surface_normals: Optional[np.ndarray],
    ) -> float:
        """计算铰链置信度"""
        confidence = 0.0

        # 1. 长度得分
        if 0.1 <= length <= 5.0:  # 合理的铰链长度范围
            confidence += 0.3

        # 2. 方向得分（铰链线通常沿展向）
        if abs(direction[0]) < 0.3:  # 主要沿 Y/Z 方向
            confidence += 0.3

        # 3. 位置得分（铰链线通常在前后缘）
        position = edge.get("position_on_surface", {})
        chord_pos = position.get("chord_position", 0.5)
        if chord_pos < 0.2 or chord_pos > 0.8:  # 靠近前后缘
            confidence += 0.2

        # 4. 几何连续性得分
        if edge.get("is_straight", True):
            confidence += 0.2

        return min(confidence, 1.0)

    def _classify_hinge_type(
        self,
        edge: Dict[str, Any],
        length: float,
    ) -> str:
        """分类铰链类型"""
        # 检查是否为分段铰链
        if edge.get("is_segmented", False):
            return "segmented"

        # 检查是否为虚拟铰链（间隙处的假设铰链）
        if edge.get("is_virtual", False):
            return "virtual"

        return "continuous"

    def _estimate_rotation_axis(
        self,
        start: np.ndarray,
        end: np.ndarray,
        direction: np.ndarray,
        surface_normals: Optional[np.ndarray],
    ) -> Optional[np.ndarray]:
        """估计旋转轴"""
        # 对于大多数控制面，旋转轴平行于铰链线
        return direction


class GapDetector:
    """间隙检测器

    检测多元素控制面（如开缝襟翼）中的间隙。
    """

    def __init__(
        self,
        min_gap_width: float = 0.005,  # 最小间隙宽度 (米)
        max_gap_width: float = 0.1,  # 最大间隙宽度 (米)
    ):
        self.min_gap_width = min_gap_width
        self.max_gap_width = max_gap_width

    def detect_gaps(
        self,
        surfaces: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        检测表面间的间隙

        Args:
            surfaces: 表面列表

        Returns:
            检测到的间隙列表
        """
        gaps = []

        # 两两比较表面
        for i, surf1 in enumerate(surfaces):
            for surf2 in surfaces[i+1:]:
                gap = self._detect_gap_between(surf1, surf2)
                if gap:
                    gaps.append(gap)

        return gaps

    def _detect_gap_between(
        self,
        surf1: Dict[str, Any],
        surf2: Dict[str, Any],
    ) -> Optional[Dict[str, Any]]:
        """检测两个表面之间的间隙"""
        # 获取边界
        bounds1 = surf1.get("bounding_box")
        bounds2 = surf2.get("bounding_box")

        if not bounds1 or not bounds2:
            return None

        # 检查是否沿弦向排列
        center1 = np.array(bounds1.get("center", [0, 0, 0]))
        center2 = np.array(bounds2.get("center", [0, 0, 0]))
        chord_diff = abs(center1[0] - center2[0])

        if chord_diff < 0.01:  # 不是沿弦向排列
            return None

        # 计算间隙宽度
        gap_width = chord_diff - (bounds1.get("length", 0) / 2) - (bounds2.get("length", 0) / 2)

        if self.min_gap_width <= gap_width <= self.max_gap_width:
            return {
                "width": gap_width,
                "orientation": "chordwise",
                "surfaces": [surf1.get("id"), surf2.get("id")],
                "type": "gap" if gap_width > 0.02 else "slot",
            }

        return None


class MotionRangeEstimator:
    """运动范围估计器"""

    # 各类控制面的典型运动范围 (度)
    TYPICAL_RANGES = {
        ControlSurfaceType.AILERON: (-25, 15),
        ControlSurfaceType.ELEVATOR: (-25, 10),
        ControlSurfaceType.RUDDER: (-30, 30),
        ControlSurfaceType.FLAP: (0, 40),
        ControlSurfaceType.SLAT: (0, 25),
        ControlSurfaceType.SPOILER: (0, 60),
        ControlSurfaceType.AIRBRAKE: (0, 90),
    }

    def estimate_motion_range(
        self,
        surface_type: ControlSurfaceType,
        geometry: ControlSurfaceGeometry,
        hinge_line: Optional[HingeLine] = None,
    ) -> MotionRange:
        """
        估计运动范围

        Args:
            surface_type: 控制面类型
            geometry: 几何信息
            hinge_line: 铰链线信息

        Returns:
            运动范围
        """
        # 获取典型范围
        if surface_type in self.TYPICAL_RANGES:
            min_angle, max_angle = self.TYPICAL_RANGES[surface_type]
        else:
            min_angle, max_angle = -30, 30

        # 根据几何调整
        if geometry:
            # 弦向位置影响运动范围
            if geometry.chord_position > 0.8:  # 后缘
                max_angle = max(max_angle, 30)
            elif geometry.chord_position < 0.2:  # 前缘
                min_angle = max(min_angle, 0)

        return MotionRange(
            min_angle=min_angle,
            max_angle=max_angle,
            neutral_position=0.0,
            has_limits=True,
            max_rate=self._estimate_max_rate(surface_type),
        )

    def _estimate_max_rate(
        self,
        surface_type: ControlSurfaceType,
    ) -> float:
        """估计最大运动速率"""
        # 典型值 (度/秒)
        rates = {
            ControlSurfaceType.AILERON: 60,
            ControlSurfaceType.ELEVATOR: 40,
            ControlSurfaceType.RUDDER: 30,
            ControlSurfaceType.FLAP: 10,
            ControlSurfaceType.SLAT: 10,
            ControlSurfaceType.SPOILER: 90,
        }
        return rates.get(surface_type, 30)


class EnhancedControlSurfaceDetector:
    """
    增强型控制面检测器

    综合铰链线检测、间隙检测和运动范围估计。
    """

    def __init__(
        self,
        min_confidence: float = 0.5,
    ):
        self.min_confidence = min_confidence
        self.hinge_detector = HingeLineDetector()
        self.gap_detector = GapDetector()
        self.motion_estimator = MotionRangeEstimator()

    def detect_control_surfaces(
        self,
        shape,
        parent_component: Optional[str] = None,
        parent_type: Optional[str] = None,
    ) -> List[EnhancedControlSurfaceResult]:
        """
        检测形状中的所有控制面

        Args:
            shape: CadQuery 形状对象
            parent_component: 父组件名称
            parent_type: 父组件类型

        Returns:
            控制面检测结果列表
        """
        results = []

        # 1. 检测铰链线
        edges = self._extract_edges(shape)
        hinge_lines = self.hinge_detector.detect_hinge_lines(edges)

        # 2. 基于铰链线分割表面
        surfaces = self._segment_surfaces_by_hinges(shape, hinge_lines)

        # 3. 检测间隙（多元素检测）
        gaps = self.gap_detector.detect_gaps(surfaces)

        # 4. 对每个表面进行分类
        for surface in surfaces:
            result = self._classify_surface(
                surface,
                hinge_lines,
                gaps,
                parent_component,
                parent_type,
            )

            if result and result.confidence >= self.min_confidence:
                results.append(result)

        return results

    def _extract_edges(self, shape) -> List[Dict[str, Any]]:
        """提取边信息"""
        # 简化实现
        return []

    def _segment_surfaces_by_hinges(
        self,
        shape,
        hinge_lines: List[HingeLine],
    ) -> List[Dict[str, Any]]:
        """根据铰链线分割表面"""
        # 简化实现
        return []

    def _classify_surface(
        self,
        surface: Dict[str, Any],
        hinge_lines: List[HingeLine],
        gaps: List[Dict[str, Any]],
        parent_component: Optional[str],
        parent_type: Optional[str],
    ) -> Optional[EnhancedControlSurfaceResult]:
        """分类表面"""
        # 获取表面特征
        features = self._extract_surface_features(surface)

        # 确定控制面类型
        surface_type = self._determine_surface_type(
            features, hinge_lines, parent_type
        )

        if surface_type == ControlSurfaceType.UNKNOWN:
            return None

        # 计算置信度
        confidence = self._calculate_classification_confidence(
            features, surface_type, hinge_lines
        )

        # 创建几何信息
        geometry = ControlSurfaceGeometry(
            area=features.get("area", 0),
            span=features.get("span", 0),
            mean_chord=features.get("chord", 0),
            thickness_ratio=features.get("thickness_ratio", 0),
            position_on_parent=features.get("position", "unknown"),
            chord_position=features.get("chord_position", 0.5),
            span_position=features.get("span_position", 0.5),
        )

        # 查找关联的铰链线
        hinge_line = self._find_associated_hinge(surface, hinge_lines)

        # 估计运动范围
        motion_range = self.motion_estimator.estimate_motion_range(
            surface_type, geometry, hinge_line
        )

        return EnhancedControlSurfaceResult(
            surface_id=f"cs_{surface.get('id', 'unknown')}",
            surface_type=surface_type,
            name=f"{surface_type.value}_{surface.get('id', 'unknown')}",
            confidence=confidence,
            geometry=geometry,
            hinge_line=hinge_line,
            motion_range=motion_range,
            parent_component=parent_component,
            parent_type=parent_type,
            is_multi_element=len(gaps) > 0,
            element_count=1 + len(gaps),
            gap_widths=[g.get("width", 0) for g in gaps],
        )

    def _extract_surface_features(self, surface: Dict[str, Any]) -> Dict[str, Any]:
        """提取表面特征"""
        return {
            "area": surface.get("area", 0),
            "span": surface.get("span", 0),
            "chord": surface.get("chord", 0),
            "thickness_ratio": surface.get("thickness_ratio", 0),
            "position": surface.get("position", "unknown"),
            "chord_position": surface.get("chord_position", 0.5),
            "span_position": surface.get("span_position", 0.5),
        }

    def _determine_surface_type(
        self,
        features: Dict[str, Any],
        hinge_lines: List[HingeLine],
        parent_type: Optional[str],
    ) -> ControlSurfaceType:
        """确定控制面类型"""
        chord_pos = features.get("chord_position", 0.5)
        span_pos = features.get("span_position", 0.5)

        # 基于父组件类型
        if parent_type == "wing":
            if chord_pos < 0.2:
                return ControlSurfaceType.SLAT
            elif chord_pos > 0.8:
                if span_pos > 0.8 or span_pos < 0.2:
                    return ControlSurfaceType.AILERON
                else:
                    return ControlSurfaceType.FLAP
        elif parent_type == "horizontal_stabilizer":
            return ControlSurfaceType.ELEVATOR
        elif parent_type == "vertical_stabilizer":
            return ControlSurfaceType.RUDDER

        return ControlSurfaceType.UNKNOWN

    def _calculate_classification_confidence(
        self,
        features: Dict[str, Any],
        surface_type: ControlSurfaceType,
        hinge_lines: List[HingeLine],
    ) -> float:
        """计算分类置信度"""
        confidence = 0.5  # 基础置信度

        # 铰链线存在加分
        if hinge_lines:
            confidence += 0.3

        # 位置合理性加分
        chord_pos = features.get("chord_position", 0.5)
        if (chord_pos < 0.2 or chord_pos > 0.8):
            confidence += 0.2

        return min(confidence, 1.0)

    def _find_associated_hinge(
        self,
        surface: Dict[str, Any],
        hinge_lines: List[HingeLine],
    ) -> Optional[HingeLine]:
        """查找关联的铰链线"""
        if not hinge_lines:
            return None

        # 返回最近的铰链线
        surface_center = np.array(surface.get("center", [0, 0, 0]))

        min_dist = float('inf')
        closest_hinge = None

        for hinge in hinge_lines:
            hinge_center = (np.array(hinge.start) + np.array(hinge.end)) / 2
            dist = np.linalg.norm(surface_center - hinge_center)

            if dist < min_dist:
                min_dist = dist
                closest_hinge = hinge

        return closest_hinge


# 便捷函数
def detect_control_surfaces(
    shape,
    parent_type: Optional[str] = None,
    min_confidence: float = 0.5,
) -> List[EnhancedControlSurfaceResult]:
    """
    检测形状中的所有控制面

    Args:
        shape: CadQuery 形状对象
        parent_type: 父组件类型 ("wing", "stabilizer", etc.)
        min_confidence: 最小置信度阈值

    Returns:
        控制面检测结果列表
    """
    detector = EnhancedControlSurfaceDetector(min_confidence=min_confidence)
    return detector.detect_control_surfaces(shape, parent_type=parent_type)
