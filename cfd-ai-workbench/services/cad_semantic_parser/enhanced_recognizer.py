"""
增强型飞机部件识别系统

提供更高的识别准确率和置信度评分。
"""

import math
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple, Union
from enum import Enum
import numpy as np

from OCP.TopAbs import TopAbs_FACE, TopAbs_EDGE
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import brepgprop_LinearProperties
from OCP.GProp import GProp_GProps
from OCP.TopExp import TopExp_Explorer
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex

logger = logging.getLogger(__name__)


class ComponentCategory(Enum):
    """部件类别"""
        # 主要结构
    FUSELAGE = "fuselage"
    WING = "wing"
    STABILIZER = "stabilizer"
    CONTROL_SURFACE = "control_surface"

    # 次要结构
    ENGINE = "engine"
    PYLON = "pylon"
    NACELLE = "nacelle"
    LANDING_GEAR = "landing_gear"

    # 气动表面
    SLAT = "slat"
    FLAP = "flap"
    AILERON = "aileron"
    ELEVATOR = "elevator"
    RUDDER = "rudder"
    SPOILER = "spoiler"

    # 其他
    UNKNOWN = "unknown"


@dataclass
class GeometricFeatures:
    """几何特征"""
    area: float
    volume: float
    perimeter: float
    aspect_ratio: float  # 长宽比
    curvature_mean: float
    curvature_std: float
    planform_area: float  # 投影面积
    span: float  # 翼展或长度
    chord: float  # 平均弦长
    thickness: float  # 最大厚度
    sweep_angle: float  # 后掠角 (度)
    dihedral_angle: float  # 上反角 (度)
    taper_ratio: float  # 尖梢比


@dataclass
class RecognitionConfidence:
    """识别置信度"""
    overall: float  # 总体置信度 (0-1)
    shape_match: float  # 形状匹配度
    size_match: float  # 尺寸匹配度
    position_match: float  # 位置匹配度
    context_match: float  # 上下文匹配度
    certainty_level: str  # "high", "medium", "low"

    def is_acceptable(self, threshold: float = 0.6) -> bool:
        """是否达到可接受阈值"""
        return self.overall >= threshold


@dataclass
class EnhancedRecognitionResult:
    """增强识别结果"""
    component_id: str
    category: ComponentCategory
    name: str
    confidence: RecognitionConfidence
    features: GeometricFeatures
    faces: List[int]
    edges: List[int]
    vertices: List[int]
    position: Tuple[float, float, float]  # 中心位置
    orientation: Tuple[float, float, float]  # 主方向
    metadata: Dict[str, Any] = field(default_factory=dict)


class FeatureExtractor:
    """几何特征提取器"""

    def __init__(self, tolerance: float = 1e-6):
        self.tolerance = tolerance

    def extract_face_features(
        self,
        face,
        face_id: int,
    ) -> Dict[str, Any]:
        """提取单面特征"""
        props = GProp_GProps()
        brepgprop_LinearProperties(face, props)

        # 基本几何属性
        area = props.Mass()
        centroid = props.CentreOfMass()

        # 表面类型
        surface = BRep_Tool.Surface_(face)
        adaptor = BRepAdaptor_Surface(surface)

        # 曲率信息
        try:
            curvature = self._calculate_curvature(adaptor, centroid)
        except:
            curvature = {"mean": 0.0, "gaussian": 0.0}

        # 法向量
        try:
            normal = self._calculate_normal(adaptor, centroid)
        except:
            normal = (0, 0, 1)

        return {
            "face_id": face_id,
            "area": area,
            "centroid": (centroid.X(), centroid.Y(), centroid.Z()),
            "normal": normal,
            "curvature": curvature,
            "type": self._classify_surface_type(adaptor),
        }

    def _calculate_curvature(
        self,
        adaptor,
        point,
    ) -> Dict[str, float]:
        """计算曲率"""
        try:
            u, v = 0.5, 0.5  # 参数空间中点
            max_curvature, min_curvature = adaptor.Curvature(u, v)

            return {
                "mean": (max_curvature + min_curvature) / 2,
                "gaussian": max_curvature * min_curvature,
                "max": max_curvature,
                "min": min_curvature,
            }
        except:
            return {"mean": 0.0, "gaussian": 0.0, "max": 0.0, "min": 0.0}

    def _calculate_normal(
        self,
        adaptor,
        point,
    ) -> Tuple[float, float, float]:
        """计算法向量"""
        try:
            u, v = 0.5, 0.5
            normal = adaptor.Normal(u, v)
            return (normal.X(), normal.Y(), normal.Z())
        except:
            return (0, 0, 1)

    def _classify_surface_type(self, adaptor) -> str:
        """分类表面类型"""
        try:
            surface_type = adaptor.GetType()
            type_names = {
                0: "plane",
                1: "cylinder",
                2: "cone",
                3: "sphere",
                4: "torus",
                5: "bezier",
                6: "bspline",
            }
            return type_names.get(surface_type, "unknown")
        except:
            return "unknown"


class ComponentClassifier:
    """部件分类器"""

    # 各类部件的典型特征范围
    COMPONENT_SIGNATURES = {
        ComponentCategory.FUSELAGE: {
            "aspect_ratio": (3.0, 15.0),  # 长细比
            "curvature_mean": (0.1, 1.0),  # 平均曲率
            "cylindrical_ratio": (0.7, 1.0),  # 圆柱面占比
        },
        ComponentCategory.WING: {
            "aspect_ratio": (2.0, 8.0),  # 展弦比
            "thickness_ratio": (0.08, 0.20),  # 厚弦比
            "sweep_angle": (0, 45),  # 后掠角
            "planar_ratio": (0.6, 0.95),  # 平面占比
        },
        ComponentCategory.STABILIZER: {
            "aspect_ratio": (2.0, 5.0),
            "thickness_ratio": (0.08, 0.15),
            "sweep_angle": (0, 35),
            "taper_ratio": (0.3, 0.7),
        },
        ComponentCategory.ENGINE: {
            "aspect_ratio": (1.5, 3.0),
            "curvature_mean": (0.5, 2.0),
            "cylindrical_ratio": (0.8, 1.0),
        },
        ComponentCategory.NACELLE: {
            "aspect_ratio": (1.2, 2.5),
            "curvature_mean": (0.3, 1.5),
            "cylindrical_ratio": (0.6, 0.95),
        },
    }

    def __init__(self):
        self.feature_extractor = FeatureExtractor()

    def classify(
        self,
        features: GeometricFeatures,
        position: Tuple[float, float, float],
        context: Optional[Dict[str, Any]] = None,
    ) -> Tuple[ComponentCategory, RecognitionConfidence]:
        """分类部件"""
        scores = {}

        # 计算与各类别的匹配度
        for category, signature in self.COMPONENT_SIGNATURES.items():
            scores[category] = self._calculate_match_score(
                features, signature, position, context
            )

        # 找出最佳匹配
        if not scores:
            return ComponentCategory.UNKNOWN, RecognitionConfidence(0, 0, 0, 0, 0, "low")

        best_category = max(scores, key=scores.get)
        best_score = scores[best_category]

        # 计算各维度置信度
        confidence = self._calculate_confidence(
            features,
            best_category,
            best_score,
            position,
            context,
        )

        return best_category, confidence

    def _calculate_match_score(
        self,
        features: GeometricFeatures,
        signature: Dict[str, Tuple[float, float]],
        position: Tuple[float, float, float],
        context: Optional[Dict[str, Any]] = None,
    ) -> float:
        """计算匹配分数"""
        match_scores = []

        # 检查每个特征维度
        for feature_key, (min_val, max_val) in signature.items():
            if not hasattr(features, feature_key):
                continue

            value = getattr(features, feature_key)

            # 计算匹配度（0-1）
            if min_val <= value <= max_val:
                # 在范围内，计算中心偏移度
                center = (min_val + max_val) / 2
                range_width = max_val - min_val
                if range_width > 0:
                    offset = abs(value - center) / (range_width / 2)
                    match_scores.append(1.0 - offset * 0.5)
                else:
                    match_scores.append(1.0)
            else:
                # 超出范围，计算惩罚
                if value < min_val:
                    penalty = max(0, 1 - (min_val - value) / min_val)
                else:
                    penalty = max(0, 1 - (value - max_val) / max_val)
                match_scores.append(penalty * 0.3)

        return sum(match_scores) / len(match_scores) if match_scores else 0.0

    def _calculate_confidence(
        self,
        features: GeometricFeatures,
        category: ComponentCategory,
        match_score: float,
        position: Tuple[float, float, float],
        context: Optional[Dict[str, Any]] = None,
    ) -> RecognitionConfidence:
        """计算置信度"""
        # 形状匹配度
        shape_match = match_score

        # 尺寸匹配度（基于预期尺寸）
        size_match = self._calculate_size_match(features, category)

        # 位置匹配度（基于预期位置）
        position_match = self._calculate_position_match(position, category, context)

        # 上下文匹配度（基于周围部件）
        context_match = self._calculate_context_match(category, context)

        # 总体置信度
        weights = [0.4, 0.25, 0.2, 0.15]  # shape, size, position, context
        overall = sum(w * m for w, m in zip(
            weights,
            [shape_match, size_match, position_match, context_match]
        ))

        # 确定确定性级别
        if overall >= 0.8:
            certainty = "high"
        elif overall >= 0.5:
            certainty = "medium"
        else:
            certainty = "low"

        return RecognitionConfidence(
            overall=overall,
            shape_match=shape_match,
            size_match=size_match,
            position_match=position_match,
            context_match=context_match,
            certainty_level=certainty,
        )

    def _calculate_size_match(
        self,
        features: GeometricFeatures,
        category: ComponentCategory,
    ) -> float:
        """计算尺寸匹配度"""
        # 预期尺寸范围（相对值）
        expected_ranges = {
            ComponentCategory.FUSELAGE: (30, 70),  # 长度（米）
            ComponentCategory.WING: (10, 40),  # 翼展（米）
            ComponentCategory.STABILIZER: (5, 15),
            ComponentCategory.ENGINE: (2, 6),
        }

        if category not in expected_ranges:
            return 0.5

        min_size, max_size = expected_ranges[category]
        size = max(features.span, features.chord)

        if min_size <= size <= max_size:
            return 1.0
        elif size < min_size:
            return max(0, 1 - (min_size - size) / min_size)
        else:
            return max(0, 1 - (size - max_size) / max_size)

    def _calculate_position_match(
        self,
        position: Tuple[float, float, float],
        category: ComponentCategory,
        context: Optional[Dict[str, Any]] = None,
    ) -> float:
        """计算位置匹配度"""
        x, y, z = position

        # 基于典型位置的期望
        if category == ComponentCategory.FUSELAGE:
            # 机身应该在中心附近
            center_dist = math.sqrt(y**2 + z**2)
            return max(0, 1 - center_dist / 5)  # 5米容差

        elif category == ComponentCategory.WING:
            # 机翼应该在机身两侧
            if abs(y) > 2 and abs(z) < 2:
                return 1.0
            return 0.5

        elif category == ComponentCategory.STABILIZER:
            # 尾翼应该在后方
            if x < -5:  # 假设机头朝向 +X
                return 1.0
            return 0.3

        return 0.5

    def _calculate_context_match(
        self,
        category: ComponentCategory,
        context: Optional[Dict[str, Any]] = None,
    ) -> float:
        """计算上下文匹配度"""
        if not context:
            return 0.5

        # 检查周围是否有预期的部件
        nearby = context.get("nearby_components", {})

        # 机身附近应该有其他部件
        if category == ComponentCategory.FUSELAGE:
            if any(count > 0 for count in nearby.values()):
                return 1.0
            return 0.3

        # 机翼应该连接到机身
        if category == ComponentCategory.WING:
            if nearby.get("fuselage", 0) > 0:
                return 1.0
            return 0.2

        return 0.5


class EnhancedComponentRecognizer:
    """
    增强型部件识别器

    提供更高的识别准确率和详细的置信度信息。
    """

    def __init__(
        self,
        tolerance: float = 1e-6,
        min_confidence: float = 0.5,
    ):
        self.tolerance = tolerance
        self.min_confidence = min_confidence
        self.feature_extractor = FeatureExtractor(tolerance)
        self.classifier = ComponentClassifier()

    def recognize(
        self,
        shape,
        context: Optional[Dict[str, Any]] = None,
    ) -> List[EnhancedRecognitionResult]:
        """
        识别形状中的所有部件

        Args:
            shape: CadQuery 形状对象
            context: 上下文信息

        Returns:
            识别结果列表
        """
        results = []

        # 提取面特征
        face_features = self._extract_all_faces(shape)

        # 分组面成区域
        regions = self._group_faces_into_regions(face_features)

        # 识别每个区域
        for region in regions:
            result = self._recognize_region(region, face_features, shape, context)
            if result and result.confidence.overall >= self.min_confidence:
                results.append(result)

        # 后处理：合并相关部件
        results = self._merge_related_components(results)

        # 后处理：验证空间一致性
        results = self._validate_spatial_consistency(results)

        return results

    def _extract_all_faces(self, shape) -> Dict[int, Dict[str, Any]]:
        """提取所有面的特征"""
        face_features = {}

        explorer = TopExp_Explorer(shape, TopAbs_FACE)
        face_id = 0

        while explorer.More():
            face = explorer.Current()
            features = self.feature_extractor.extract_face_features(face, face_id)
            face_features[face_id] = features
            face_id += 1
            explorer.Next()

        return face_features

    def _group_faces_into_regions(
        self,
        face_features: Dict[int, Dict[str, Any]],
    ) -> List[List[int]]:
        """将面分组为区域"""
        regions = []
        used_faces = set()

        # 按法向量和曲率分组
        for face_id, features in face_features.items():
            if face_id in used_faces:
                continue

            region = [face_id]
            used_faces.add(face_id)

            # 查找相邻且特征相似的面
            for other_id, other_features in face_features.items():
                if other_id in used_faces:
                    continue

                if self._are_faces_similar(features, other_features):
                    region.append(other_id)
                    used_faces.add(other_id)

            regions.append(region)

        return regions

    def _are_faces_similar(
        self,
        features1: Dict[str, Any],
        features2: Dict[str, Any],
        threshold: float = 0.1,
    ) -> bool:
        """判断两个面是否相似"""
        # 法向量相似性
        normal1 = np.array(features1["normal"])
        normal2 = np.array(features2["normal"])
        normal_similarity = np.dot(normal1, normal2)

        # 曲率相似性
        curv1 = features1["curvature"]["mean"]
        curv2 = features2["curvature"]["mean"]
        curv_diff = abs(curv1 - curv2) / (abs(curv1) + abs(curv2) + 1e-6)

        return normal_similarity > 0.9 and curv_diff < threshold

    def _recognize_region(
        self,
        region: List[int],
        face_features: Dict[int, Dict[str, Any]],
        shape,
        context: Optional[Dict[str, Any]] = None,
    ) -> Optional[EnhancedRecognitionResult]:
        """识别单个区域"""
        # 计算区域几何特征
        features = self._calculate_region_features(region, face_features)

        # 计算位置和方向
        position = self._calculate_region_position(region, face_features)
        orientation = self._calculate_region_orientation(region, face_features)

        # 分类
        category, confidence = self.classifier.classify(
            features, position, context
        )

        # 生成结果
        return EnhancedRecognitionResult(
            component_id=f"comp_{region[0]}",
            category=category,
            name=self._generate_component_name(category, region),
            confidence=confidence,
            features=features,
            faces=region,
            edges=[],
            vertices=[],
            position=position,
            orientation=orientation,
        )

    def _calculate_region_features(
        self,
        region: List[int],
        face_features: Dict[int, Dict[str, Any]],
    ) -> GeometricFeatures:
        """计算区域几何特征"""
        total_area = 0
        total_volume = 0
        centroids = []

        for face_id in region:
            features = face_features[face_id]
            total_area += features["area"]
            centroids.append(features["centroid"])

        # 计算组合特征
        avg_centroid = np.mean(centroids, axis=0)

        # 计算包围盒
        all_centroids = np.array(centroids)
        min_pt = all_centroids.min(axis=0)
        max_pt = all_centroids.max(axis=0)
        span = max_pt - min_pt

        # 翼展、弦长、厚度
        span = max(span[1], span[2])  # Y或Z方向最大
        chord = span[0]  # X方向
        thickness = min(span[1], span[2])  # 最小方向

        return GeometricFeatures(
            area=total_area,
            volume=total_area * thickness / 3,  # 粗略估计
            perimeter=2 * (span + chord),
            aspect_ratio=span / max(chord, 0.01),
            curvature_mean=0,
            curvature_std=0,
            planform_area=span * chord,
            span=span,
            chord=chord,
            thickness=thickness,
            sweep_angle=0,
            dihedral_angle=0,
            taper_ratio=1.0,
        )

    def _calculate_region_position(
        self,
        region: List[int],
        face_features: Dict[int, Dict[str, Any]],
    ) -> Tuple[float, float, float]:
        """计算区域中心位置"""
        centroids = [
            face_features[fid]["centroid"]
            for fid in region
        ]
        avg = np.mean(centroids, axis=0)
        return tuple(avg)

    def _calculate_region_orientation(
        self,
        region: List[int],
        face_features: Dict[int, Any],
    ) -> Tuple[float, float, float]:
        """计算区域主方向"""
        normals = [
            face_features[fid]["normal"]
            for fid in region
        ]
        avg = np.mean(normals, axis=0)
        norm = np.linalg.norm(avg)
        if norm > 0:
            avg = avg / norm
        return tuple(avg)

    def _generate_component_name(
        self,
        category: ComponentCategory,
        region: List[int],
    ) -> str:
        """生成部件名称"""
        return f"{category.value}_{region[0]}"

    def _merge_related_components(
        self,
        results: List[EnhancedRecognitionResult],
    ) -> List[EnhancedRecognitionResult]:
        """合并相关部件"""
        # 按类别分组
        by_category = {}
        for result in results:
            category = result.category
            if category not in by_category:
                by_category[category] = []
            by_category[category].append(result)

        merged = []
        for category, components in by_category.items():
            if len(components) == 1:
                merged.extend(components)
            else:
                # 合并同类部件
                merged.append(self._merge_components(components))

        return merged

    def _merge_components(
        self,
        components: List[EnhancedRecognitionResult],
    ) -> EnhancedRecognitionResult:
        """合并多个部件"""
        # 使用第一个作为基础
        base = components[0]

        # 合并面、边、顶点
        all_faces = []
        all_edges = []
        all_vertices = []

        for comp in components:
            all_faces.extend(comp.faces)
            all_edges.extend(comp.edges)
            all_vertices.extend(comp.vertices)

        # 重新计算特征
        total_area = sum(c.features.area for c in components)

        # 合并置信度（取平均）
        avg_conf = RecognitionConfidence(
            overall=sum(c.confidence.overall for c in components) / len(components),
            shape_match=sum(c.confidence.shape_match for c in components) / len(components),
            size_match=sum(c.confidence.size_match for c in components) / len(components),
            position_match=sum(c.confidence.position_match for c in components) / len(components),
            context_match=sum(c.confidence.context_match for c in components) / len(components),
            certainty_level="medium",
        )

        return EnhancedRecognitionResult(
            component_id=base.component_id + "_merged",
            category=base.category,
            name=base.category.value,
            confidence=avg_conf,
            features=base.features,  # 简化，实际应重新计算
            faces=all_faces,
            edges=all_edges,
            vertices=all_vertices,
            position=base.position,
            orientation=base.orientation,
        )

    def _validate_spatial_consistency(
        self,
        results: List[EnhancedRecognitionResult],
    ) -> List[EnhancedRecognitionResult]:
        """验证空间一致性"""
        # 过滤掉空间上不合理的识别结果
        valid = []

        for result in results:
            # 检查置信度
            if result.confidence.certainty_level == "low":
                continue

            # 检查位置合理性
            if self._is_position_valid(result, results):
                valid.append(result)

        return valid

    def _is_position_valid(
        self,
        result: EnhancedRecognitionResult,
        all_results: List[EnhancedRecognitionResult],
    ) -> bool:
        """检查位置是否合理"""
        # 简化验证：检查是否与其他部件有明显重叠
        for other in all_results:
            if other.component_id == result.component_id:
                continue

            dist = np.linalg.norm(
                np.array(result.position) - np.array(other.position)
            )

            # 如果距离太近，可能是重复识别
            if dist < 1.0:  # 1米阈值
                return False

        return True


# 便捷函数
def recognize_components(
    shape,
    min_confidence: float = 0.5,
) -> List[EnhancedRecognitionResult]:
    """
    识别形状中的所有飞机部件

    Args:
        shape: CadQuery 形状对象
        min_confidence: 最小置信度阈值

    Returns:
        识别结果列表
    """
    recognizer = EnhancedComponentRecognizer(min_confidence=min_confidence)
    return recognizer.recognize(shape)
