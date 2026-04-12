"""
ML 辅助组件分类器

提供基于机器学习的 CAD 组件识别功能。
"""

import logging
import pickle
import math
from typing import Any, Dict, List, Optional, Tuple, Union
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from datetime import datetime
import hashlib

from ..exceptions import (
    CADProcessingError,
    RecognitionError,
    CADSeverity,
)

logger = logging.getLogger(__name__)


class ModelType(Enum):
    """模型类型"""
    RANDOM_FOREST = "random_forest"
    XGBOOST = "xgboost"
    SVM = "svm"
    RULE_BASED = "rule_based"  # 降级方案


@dataclass
class FeatureVector:
    """特征向量"""
    # 几何特征
    volume: float = 0.0
    surface_area: float = 0.0
    aspect_ratio_x: float = 0.0
    aspect_ratio_y: float = 0.0
    aspect_ratio_z: float = 0.0
    
    # 拓扑特征
    face_count: int = 0
    edge_count: int = 0
    vertex_count: int = 0
    solid_count: int = 0
    
    # 位置特征
    centroid_x: float = 0.0
    centroid_y: float = 0.0
    centroid_z: float = 0.0
    
    # 形状特征
    compactness: float = 0.0  # 表面积/体积^(2/3)
    sphericity: float = 0.0
    
    # 上下文特征
    neighbors_count: int = 0
    parent_component: Optional[str] = None
    
    def to_array(self) -> List[float]:
        """转换为 numpy 数组"""
        return [
            self.volume, self.surface_area,
            self.aspect_ratio_x, self.aspect_ratio_y, self.aspect_ratio_z,
            float(self.face_count), float(self.edge_count), float(self.vertex_count),
            self.centroid_x, self.centroid_y, self.centroid_z,
            self.compactness, self.sphericity,
            float(self.neighbors_count),
        ]


@dataclass
class ClassificationResult:
    """分类结果"""
    component_type: str
    confidence: float
    probability_distribution: Dict[str, float]
    model_used: ModelType
    feature_importance: Optional[Dict[str, float]] = None


class GeometryFeatureExtractor:
    """
    几何特征提取器
    
    从 CAD 形状中提取用于机器学习的特征。
    """
    
    def __init__(self, normalize: bool = True):
        self.normalize = normalize
        self._feature_stats: Dict[str, Tuple[float, float]] = {}  # mean, std
    
    def extract(self, shape, context: Optional[Dict] = None) -> FeatureVector:
        """
        提取特征
        
        Args:
            shape: CadQuery 形状对象
            context: 上下文信息
            
        Returns:
            特征向量
        """
        features = FeatureVector()
        
        # 获取边界框
        bbox = shape.BoundingBox()
        
        # 几何特征
        features.volume = max(shape.Volume(), 1e-10)
        features.surface_area = max(shape.Area(), 1e-10)
        
        # 尺寸
        size_x = bbox.xmax - bbox.xmin
        size_y = bbox.ymax - bbox.ymin
        size_z = bbox.zmax - bbox.zmin
        max_size = max(size_x, size_y, size_z, 1e-10)
        
        features.aspect_ratio_x = size_x / max_size
        features.aspect_ratio_y = size_y / max_size
        features.aspect_ratio_z = size_z / max_size
        
        # 拓扑特征
        features.face_count = self._count_faces(shape)
        features.edge_count = self._count_edges(shape)
        features.vertex_count = self._count_vertices(shape)
        features.solid_count = self._count_solids(shape)
        
        # 位置特征 (质心)
        features.centroid_x = (bbox.xmin + bbox.xmax) / 2
        features.centroid_y = (bbox.ymin + bbox.ymax) / 2
        features.centroid_z = (bbox.zmin + bbox.zmax) / 2
        
        # 形状特征
        vol_power = max(features.volume, 1e-10)
        features.compactness = features.surface_area / (vol_power ** (2/3))
        features.sphericity = self._calculate_sphericity(features.volume, features.surface_area)
        
        # 上下文特征
        if context:
            features.neighbors_count = context.get("neighbors_count", 0)
            features.parent_component = context.get("parent_component")
        
        return features
    
    def extract_batch(self, shapes: List[Any], contexts: Optional[List[Dict]] = None) -> List[FeatureVector]:
        """批量提取特征"""
        results = []
        for i, shape in enumerate(shapes):
            ctx = contexts[i] if contexts and i < len(contexts) else None
            results.append(self.extract(shape, ctx))
        return results
    
    def _count_faces(self, shape) -> int:
        """统计面数"""
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_FACE
            return sum(1 for _ in TopExp_Explorer(shape, TopAbs_FACE))
        except:
            return 0
    
    def _count_edges(self, shape) -> int:
        """统计边数"""
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_EDGE
            return sum(1 for _ in TopExp_Explorer(shape, TopAbs_EDGE))
        except:
            return 0
    
    def _count_vertices(self, shape) -> int:
        """统计顶点数"""
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_VERTEX
            return sum(1 for _ in TopExp_Explorer(shape, TopAbs_VERTEX))
        except:
            return 0
    
    def _count_solids(self, shape) -> int:
        """统计实体数"""
        try:
            from OCP.TopExp import TopExp_Explorer
            from OCP.TopAbs import TopAbs_SOLID
            return sum(1 for _ in TopExp_Explorer(shape, TopAbs_SOLID))
        except:
            return 0
    
    def _calculate_sphericity(self, volume: float, surface_area: float) -> float:
        """计算球度"""
        if surface_area < 1e-10:
            return 0.0
        # 球度 = (π^(1/3) * (6V)^(2/3)) / A
        numerator = math.pi ** (1/3) * (6 * volume) ** (2/3)
        return numerator / surface_area
    
    def fit_normalizer(self, features: List[FeatureVector]):
        """拟合归一化参数"""
        if not features:
            return
        
        arrays = [f.to_array() for f in features]
        n_features = len(arrays[0])
        
        for i in range(n_features):
            values = [arr[i] for arr in arrays]
            mean_val = sum(values) / len(values)
            std_val = (sum((v - mean_val) ** 2 for v in values) / len(values)) ** 0.5
            self._feature_stats[f"feature_{i}"] = (mean_val, std_val if std_val > 1e-10 else 1.0)


class MLComponentClassifier:
    """
    ML 组件分类器
    
    使用机器学习模型识别 CAD 组件类型。
    """
    
    def __init__(
        self,
        model_type: ModelType = ModelType.RANDOM_FOREST,
        model_path: Optional[str] = None,
    ):
        self.model_type = model_type
        self.model_path = model_path
        self.model = None
        self.label_encoder: Dict[str, int] = {}
        self.label_decoder: Dict[int, str] = {}
        self.feature_extractor = GeometryFeatureExtractor()
        
        # 检查 ML 库可用性
        self._has_sklearn = self._check_sklearn()
        self._has_xgboost = self._check_xgboost()
        
        if model_path:
            self.load(model_path)
        elif not self._has_sklearn:
            # 降级到基于规则的分类
            self.model_type = ModelType.RULE_BASED
            logger.warning("scikit-learn not available, using rule-based classification")
    
    def train(
        self,
        shapes: List[Any],
        labels: List[str],
        contexts: Optional[List[Dict]] = None,
    ) -> "TrainingResult":
        """
        训练模型
        
        Args:
            shapes: 训练形状列表
            labels: 对应的标签列表
            contexts: 上下文信息列表
            
        Returns:
            训练结果
        """
        # 提取特征
        features = self.feature_extractor.extract_batch(shapes, contexts)
        
        # 拟合归一化
        self.feature_extractor.fit_normalizer(features)
        
        # 编码标签
        unique_labels = list(set(labels))
        self.label_encoder = {label: i for i, label in enumerate(unique_labels)}
        self.label_decoder = {i: label for label, i in self.label_encoder.items()}
        
        # 训练模型
        if self.model_type == ModelType.RULE_BASED:
            return self._train_rule_based(features, labels)
        
        if not self._has_sklearn:
            self.model_type = ModelType.RULE_BASED
            return self._train_rule_based(features, labels)
        
        try:
            if self.model_type == ModelType.RANDOM_FOREST:
                return self._train_random_forest(features, labels)
            elif self.model_type == ModelType.XGBOOST and self._has_xgboost:
                return self._train_xgboost(features, labels)
            else:
                return self._train_random_forest(features, labels)
        except Exception as e:
            logger.error(f"ML training failed: {e}, falling back to rule-based")
            self.model_type = ModelType.RULE_BASED
            return self._train_rule_based(features, labels)
    
    def predict(
        self,
        shape,
        context: Optional[Dict] = None,
        return_probabilities: bool = True,
    ) -> ClassificationResult:
        """
        预测组件类型
        
        Args:
            shape: CadQuery 形状对象
            context: 上下文信息
            return_probabilities: 是否返回概率分布
            
        Returns:
            分类结果
        """
        # 提取特征
        features = self.feature_extractor.extract(shape, context)
        
        if self.model_type == ModelType.RULE_BASED or self.model is None:
            return self._predict_rule_based(features, shape)
        
        try:
            return self._predict_ml(features, return_probabilities)
        except Exception as e:
            logger.warning(f"ML prediction failed: {e}, using rule-based fallback")
            return self._predict_rule_based(features, shape)
    
    def save(self, path: str):
        """保存模型"""
        model_data = {
            "model": self.model,
            "model_type": self.model_type,
            "label_encoder": self.label_encoder,
            "label_decoder": self.label_decoder,
            "feature_stats": self.feature_extractor._feature_stats,
            "saved_at": datetime.utcnow().isoformat(),
        }
        
        with open(path, "wb") as f:
            pickle.dump(model_data, f)
        
        logger.info(f"Model saved to {path}")
    
    def load(self, path: str):
        """加载模型"""
        with open(path, "rb") as f:
            model_data = pickle.load(f)
        
        self.model = model_data["model"]
        self.model_type = model_data["model_type"]
        self.label_encoder = model_data["label_encoder"]
        self.label_decoder = model_data["label_decoder"]
        self.feature_extractor._feature_stats = model_data.get("feature_stats", {})
        
        logger.info(f"Model loaded from {path}")
    
    def _check_sklearn(self) -> bool:
        """检查 scikit-learn 是否可用"""
        try:
            import sklearn
            return True
        except ImportError:
            return False
    
    def _check_xgboost(self) -> bool:
        """检查 XGBoost 是否可用"""
        try:
            import xgboost
            return True
        except ImportError:
            return False
    
    def _train_random_forest(
        self,
        features: List[FeatureVector],
        labels: List[str],
    ) -> "TrainingResult":
        """训练随机森林"""
        from sklearn.ensemble import RandomForestClassifier
        
        X = [f.to_array() for f in features]
        y = [self.label_encoder[label] for label in labels]
        
        self.model = RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            random_state=42,
        )
        self.model.fit(X, y)
        
        return TrainingResult(
            accuracy=self.model.score(X, y),
            model_type=ModelType.RANDOM_FOREST,
            training_samples=len(labels),
        )
    
    def _train_xgboost(
        self,
        features: List[FeatureVector],
        labels: List[str],
    ) -> "TrainingResult":
        """训练 XGBoost"""
        import xgboost as xgb
        
        X = [f.to_array() for f in features]
        y = [self.label_encoder[label] for label in labels]
        
        self.model = xgb.XGBClassifier(
            n_estimators=100,
            max_depth=6,
            learning_rate=0.1,
        )
        self.model.fit(X, y)
        
        return TrainingResult(
            accuracy=self.model.score(X, y),
            model_type=ModelType.XGBOOST,
            training_samples=len(labels),
        )
    
    def _train_rule_based(
        self,
        features: List[FeatureVector],
        labels: List[str],
    ) -> "TrainingResult":
        """训练基于规则的分类器"""
        # 构建规则: 按特征范围统计标签
        self.model = {}
        
        for feat, label in zip(features, labels):
            if label not in self.model:
                self.model[label] = {
                    "volume_range": [float("inf"), float("-inf")],
                    "aspect_range": [float("inf"), float("-inf")],
                    "face_range": [float("inf"), float("-inf")],
                    "count": 0,
                }
            
            rule = self.model[label]
            rule["volume_range"][0] = min(rule["volume_range"][0], feat.volume)
            rule["volume_range"][1] = max(rule["volume_range"][1], feat.volume)
            rule["aspect_range"][0] = min(rule["aspect_range"][0], feat.aspect_ratio_x)
            rule["aspect_range"][1] = max(rule["aspect_range"][1], feat.aspect_ratio_x)
            rule["face_range"][0] = min(rule["face_range"][0], feat.face_count)
            rule["face_range"][1] = max(rule["face_range"][1], feat.face_count)
            rule["count"] += 1
        
        return TrainingResult(
            accuracy=0.7,  # 估计准确率
            model_type=ModelType.RULE_BASED,
            training_samples=len(labels),
        )
    
    def _predict_ml(
        self,
        features: FeatureVector,
        return_probabilities: bool,
    ) -> ClassificationResult:
        """使用 ML 模型预测"""
        X = [features.to_array()]
        
        pred_int = self.model.predict(X)[0]
        pred_label = self.label_decoder[pred_int]
        
        result = ClassificationResult(
            component_type=pred_label,
            confidence=0.0,
            probability_distribution={},
            model_used=self.model_type,
        )
        
        if return_probabilities and hasattr(self.model, "predict_proba"):
            probs = self.model.predict_proba(X)[0]
            for i, prob in enumerate(probs):
                label = self.label_decoder[i]
                result.probability_distribution[label] = float(prob)
            result.confidence = float(max(probs))
        else:
            result.confidence = 0.8
        
        return result
    
    def _predict_rule_based(
        self,
        features: FeatureVector,
        shape,
    ) -> ClassificationResult:
        """基于规则预测"""
        if not self.model:
            # 默认规则
            return ClassificationResult(
                component_type="unknown",
                confidence=0.5,
                probability_distribution={"unknown": 1.0},
                model_used=ModelType.RULE_BASED,
            )
        
        # 匹配规则
        best_match = None
        best_score = 0
        
        for label, rule in self.model.items():
            score = 0
            
            # 检查体积范围
            if rule["volume_range"][0] <= features.volume <= rule["volume_range"][1]:
                score += 1
            
            # 检查长宽比范围
            if rule["aspect_range"][0] <= features.aspect_ratio_x <= rule["aspect_range"][1]:
                score += 1
            
            # 检查面数范围
            if rule["face_range"][0] <= features.face_count <= rule["face_range"][1]:
                score += 1
            
            if score > best_score:
                best_score = score
                best_match = label
        
        confidence = min(0.9, 0.5 + best_score * 0.15)
        
        return ClassificationResult(
            component_type=best_match or "unknown",
            confidence=confidence,
            probability_distribution={best_match or "unknown": confidence},
            model_used=ModelType.RULE_BASED,
        )


@dataclass
class TrainingResult:
    """训练结果"""
    accuracy: float
    model_type: ModelType
    training_samples: int
    training_time: float = 0.0
    feature_importance: Optional[Dict[str, float]] = None
