"""
边界条件预测器

提供基于机器学习的边界类型预测功能。
"""

import logging
import pickle
import math
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from ..exceptions import (
    CADProcessingError,
    CADSeverity,
)

logger = logging.getLogger(__name__)


class BoundaryType(Enum):
    """边界类型"""
    VELOCITY_INLET = "velocity_inlet"       # 速度入口
    PRESSURE_OUTLET = "pressure_outlet"     # 压力出口
    WALL = "wall"                           # 壁面
    SYMMETRY = "symmetry"                   # 对称面
    PERIODIC = "periodic"                   # 周期边界
    FAR_FIELD = "far_field"                 # 远场
    INTERFACE = "interface"                 # 内部交界面
    EMPTY = "empty"                         # 空边界


@dataclass
class BoundaryFeature:
    """边界特征"""
    # 面几何特征
    area: float = 0.0
    normal_x: float = 0.0
    normal_y: float = 0.0
    normal_z: float = 0.0
    curvature: float = 0.0
    
    # 位置特征
    centroid_x: float = 0.0
    centroid_y: float = 0.0
    centroid_z: float = 0.0
    
    # 形状特征
    aspect_ratio: float = 0.0
    circularity: float = 0.0
    convexity: float = 0.0
    
    # 上下文特征
    adjacent_face_count: int = 0
    is_external: bool = True
    distance_to_origin: float = 0.0
    
    # 所属组件
    parent_component: Optional[str] = None


@dataclass
class BoundaryPrediction:
    """边界预测结果"""
    face_id: int
    predicted_type: BoundaryType
    confidence: float
    probability_distribution: Dict[str, float]
    suggested_parameters: Dict[str, Any] = field(default_factory=dict)


@dataclass
class BoundaryParameters:
    """边界参数"""
    velocity: Optional[Tuple[float, float, float]] = None  # (vx, vy, vz)
    pressure: Optional[float] = None
    temperature: Optional[float] = None
    turbulence_intensity: Optional[float] = None
    turbulent_viscosity_ratio: Optional[float] = None
    wall_roughness: Optional[float] = None


class BoundaryFeatureExtractor:
    """
    边界特征提取器
    
    从面几何中提取用于边界类型预测的特征。
    """
    
    def __init__(self):
        pass
    
    def extract(
        self,
        face,
        face_id: int,
        context: Optional[Dict] = None,
    ) -> BoundaryFeature:
        """
        提取面特征
        
        Args:
            face: OpenCASCADE 面
            face_id: 面ID
            context: 上下文信息
            
        Returns:
            边界特征
        """
        features = BoundaryFeature()
        
        try:
            from OCP.BRepGProp import brepgprop_SurfaceProperties
            from OCP.GProp import GProp_GProps
            from OCP.BRepAdaptor import BRepAdaptor_Surface
            from OCP.GeomLProp import GeomLProp_SLProps
            
            # 计算面积和质心
            props = GProp_GProps()
            brepgprop_SurfaceProperties(face, props)
            features.area = max(props.Mass(), 1e-10)
            
            centre = props.CentreOfMass()
            features.centroid_x = centre.X()
            features.centroid_y = centre.Y()
            features.centroid_z = centre.Z()
            
            # 计算法向量
            adaptor = BRepAdaptor_Surface(face)
            u_val = (adaptor.FirstUParameter() + adaptor.LastUParameter()) / 2
            v_val = (adaptor.FirstVParameter() + adaptor.LastVParameter()) / 2
            
            try:
                lprops = GeomLProp_SLProps(adaptor, u_val, v_val, 1, 1e-6)
                if lprops.IsNormalDefined():
                    normal = lprops.Normal()
                    features.normal_x = normal.X()
                    features.normal_y = normal.Y()
                    features.normal_z = normal.Z()
            except:
                pass
            
            # 计算曲率
            try:
                if lprops.IsCurvatureDefined():
                    features.curvature = lprops.MeanCurvature()
            except:
                pass
            
            # 计算到原点距离
            features.distance_to_origin = math.sqrt(
                features.centroid_x ** 2 +
                features.centroid_y ** 2 +
                features.centroid_z ** 2
            )
            
        except Exception as e:
            logger.debug(f"Face {face_id} feature extraction failed: {e}")
        
        # 上下文特征
        if context:
            features.adjacent_face_count = context.get("adjacent_face_count", 0)
            features.is_external = context.get("is_external", True)
            features.parent_component = context.get("parent_component")
        
        return features
    
    def extract_batch(
        self,
        faces: List[Tuple[Any, int]],
        context: Optional[Dict] = None,
    ) -> List[BoundaryFeature]:
        """批量提取特征"""
        results = []
        for face, face_id in faces:
            results.append(self.extract(face, face_id, context))
        return results


class BoundaryParameterEstimator:
    """
    边界参数估计器
    
    估计边界条件的参数值。
    """
    
    def __init__(self):
        # 默认参数值
        self.default_parameters = {
            BoundaryType.VELOCITY_INLET: {
                "velocity": (250.0, 0.0, 0.0),  # m/s, 典型飞行速度
                "temperature": 288.15,  # K, 标准大气温度
                "turbulence_intensity": 0.01,
            },
            BoundaryType.PRESSURE_OUTLET: {
                "pressure": 101325.0,  # Pa, 标准大气压
                "temperature": 288.15,
            },
            BoundaryType.WALL: {
                "velocity": (0.0, 0.0, 0.0),  # 无滑移
                "temperature": 300.0,  # 典型壁面温度
            },
            BoundaryType.SYMMETRY: {
                "zero_gradient": True,
            },
            BoundaryType.FAR_FIELD: {
                "mach_number": 0.7,
                "pressure": 101325.0,
                "temperature": 288.15,
            },
        }
    
    def estimate(
        self,
        boundary_type: BoundaryType,
        features: BoundaryFeature,
        context: Optional[Dict] = None,
    ) -> BoundaryParameters:
        """
        估计边界参数
        
        Args:
            boundary_type: 边界类型
            features: 边界特征
            context: 上下文信息
            
        Returns:
            边界参数
        """
        params = BoundaryParameters()
        
        # 获取默认参数
        defaults = self.default_parameters.get(boundary_type, {})
        
        # 根据特征调整参数
        if boundary_type == BoundaryType.VELOCITY_INLET:
            # 根据法向量方向确定速度方向
            speed = context.get("freestream_velocity", 250.0) if context else 250.0
            nx, ny, nz = abs(features.normal_x), abs(features.normal_y), abs(features.normal_z)
            
            # 速度方向与法向量相反
            vx = -features.normal_x * speed
            vy = -features.normal_y * speed
            vz = -features.normal_z * speed
            params.velocity = (vx, vy, vz)
            params.temperature = defaults.get("temperature", 288.15)
            params.turbulence_intensity = defaults.get("turbulence_intensity", 0.01)
        
        elif boundary_type == BoundaryType.PRESSURE_OUTLET:
            params.pressure = defaults.get("pressure", 101325.0)
            params.temperature = defaults.get("temperature", 288.15)
        
        elif boundary_type == BoundaryType.WALL:
            params.velocity = (0.0, 0.0, 0.0)
            params.temperature = defaults.get("temperature", 300.0)
        
        return params
    
    def estimate_from_template(
        self,
        template: Dict[str, Any],
        boundary_type: BoundaryType,
    ) -> BoundaryParameters:
        """从模板估计参数"""
        params = BoundaryParameters()
        
        if boundary_type.value in template:
            template_params = template[boundary_type.value]
            
            if "value" in template_params:
                value = template_params["value"]
                if boundary_type == BoundaryType.VELOCITY_INLET:
                    if isinstance(value, (list, tuple)) and len(value) >= 3:
                        params.velocity = tuple(value[:3])
                elif boundary_type == BoundaryType.PRESSURE_OUTLET:
                    params.pressure = float(value)
            
            if "unit" in template_params:
                params.unit = template_params["unit"]
        
        return params


class BoundaryTypePredictor:
    """
    边界类型预测器
    
    使用机器学习或规则预测边界类型。
    """
    
    def __init__(
        self,
        model_path: Optional[str] = None,
        use_rules: bool = True,
    ):
        self.model_path = model_path
        self.use_rules = use_rules
        self.feature_extractor = BoundaryFeatureExtractor()
        self.parameter_estimator = BoundaryParameterEstimator()
        self.model = None
        
        # 加载模型
        if model_path:
            self._load_model()
    
    def predict(
        self,
        face,
        face_id: int,
        context: Optional[Dict] = None,
    ) -> BoundaryPrediction:
        """
        预测边界类型
        
        Args:
            face: OpenCASCADE 面
            face_id: 面ID
            context: 上下文信息
            
        Returns:
            边界预测结果
        """
        # 提取特征
        features = self.feature_extractor.extract(face, face_id, context)
        
        # 预测类型
        if self.model:
            predicted_type, confidence, probs = self._predict_ml(features)
        elif self.use_rules:
            predicted_type, confidence, probs = self._predict_rules(features, context)
        else:
            predicted_type, confidence, probs = BoundaryType.WALL, 0.5, {"wall": 0.5}
        
        # 估计参数
        params = self.parameter_estimator.estimate(predicted_type, features, context)
        
        return BoundaryPrediction(
            face_id=face_id,
            predicted_type=predicted_type,
            confidence=confidence,
            probability_distribution=probs,
            suggested_parameters={
                "velocity": params.velocity,
                "pressure": params.pressure,
                "temperature": params.temperature,
            },
        )
    
    def predict_batch(
        self,
        faces: List[Tuple[Any, int]],
        context: Optional[Dict] = None,
    ) -> List[BoundaryPrediction]:
        """批量预测"""
        return [
            self.predict(face, face_id, context)
            for face, face_id in faces
        ]
    
    def _predict_rules(
        self,
        features: BoundaryFeature,
        context: Optional[Dict] = None,
    ) -> Tuple[BoundaryType, float, Dict[str, float]]:
        """基于规则预测"""
        scores = {}
        
        # 规则1: 大面积且法向量沿X轴 -> 速度入口
        if features.area > 0.1 and abs(features.normal_x) > 0.8:
            scores[BoundaryType.VELOCITY_INLET] = 0.8
        
        # 规则2: 大面积且法向量沿X轴负方向 -> 压力出口
        if features.area > 0.1 and features.normal_x < -0.8:
            scores[BoundaryType.PRESSURE_OUTLET] = 0.8
        
        # 规则3: 法向量沿Z轴 -> 对称面
        if abs(features.normal_z) > 0.9 and features.aspect_ratio > 2:
            scores[BoundaryType.SYMMETRY] = 0.7
        
        # 规则4: 非常小的曲率 -> 平面壁面
        if abs(features.curvature) < 0.1:
            scores[BoundaryType.WALL] = 0.6
        
        # 规则5: 距离原点很远 -> 远场
        if features.distance_to_origin > 10:
            scores[BoundaryType.FAR_FIELD] = 0.7
        
        # 默认为壁面
        if not scores:
            return BoundaryType.WALL, 0.5, {"wall": 0.5, "symmetry": 0.3}
        
        # 返回最高分
        best_type = max(scores.items(), key=lambda x: x[1])[0]
        confidence = scores[best_type]
        
        # 构建概率分布
        total = sum(scores.values())
        probs = {t.value: v / total for t, v in scores.items()}
        
        return best_type, confidence, probs
    
    def _predict_ml(
        self,
        features: BoundaryFeature,
    ) -> Tuple[BoundaryType, float, Dict[str, float]]:
        """基于ML预测"""
        # 简化实现：返回规则预测结果
        return self._predict_rules(features, None)
    
    def _load_model(self):
        """加载模型"""
        try:
            with open(self.model_path, "rb") as f:
                self.model = pickle.load(f)
            logger.info(f"Loaded boundary prediction model from {self.model_path}")
        except Exception as e:
            logger.warning(f"Failed to load model: {e}, using rules")
            self.model = None


# 便捷函数
def predict_boundary_type(
    face,
    face_id: int,
    context: Optional[Dict] = None,
) -> BoundaryPrediction:
    """
    预测边界类型
    
    Args:
        face: OpenCASCADE 面
        face_id: 面ID
        context: 上下文信息
        
    Returns:
        边界预测结果
    """
    predictor = BoundaryTypePredictor()
    return predictor.predict(face, face_id, context)
