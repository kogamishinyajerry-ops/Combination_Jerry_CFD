"""
用户反馈学习系统

收集用户反馈并用于持续改进模型。
"""

import logging
import json
import hashlib
import time
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict

from ..exceptions import (
    CADProcessingError,
    CADSeverity,
)

logger = logging.getLogger(__name__)


class FeedbackQuality(Enum):
    """反馈质量"""
    HIGH = "high"           # 高质量（专家标注）
    MEDIUM = "medium"       # 中等质量（有经验用户）
    LOW = "low"            # 低质量（普通用户）
    AUTO = "auto"          # 自动生成


@dataclass
class FeedbackEntry:
    """反馈条目"""
    entry_id: str
    file_id: str
    face_id: int
    
    # 预测结果
    predicted_type: str
    predicted_confidence: float
    
    # 用户修正
    corrected_type: str
    correct: bool
    
    # 元数据
    user_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    quality: FeedbackQuality = FeedbackQuality.MEDIUM
    
    # 特征（可选）
    features: Optional[Dict[str, Any]] = None
    
    # 上下文
    context: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "entry_id": self.entry_id,
            "file_id": self.file_id,
            "face_id": self.face_id,
            "predicted_type": self.predicted_type,
            "predicted_confidence": self.predicted_confidence,
            "corrected_type": self.corrected_type,
            "correct": self.correct,
            "user_id": self.user_id,
            "timestamp": self.timestamp.isoformat(),
            "quality": self.quality.value,
            "features": self.features,
            "context": self.context,
        }


@dataclass
class FeedbackStats:
    """反馈统计"""
    total_entries: int = 0
    correct_predictions: int = 0
    incorrect_predictions: int = 0
    by_type: Dict[str, Dict[str, int]] = field(default_factory=dict)
    by_confidence: Dict[str, List[float]] = field(default_factory=dict)
    quality_distribution: Dict[str, int] = field(default_factory=dict)


class FeedbackCollector:
    """
    反馈收集器
    
    收集和验证用户反馈。
    """
    
    def __init__(
        self,
        min_quality: FeedbackQuality = FeedbackQuality.MEDIUM,
        auto_validate: bool = True,
    ):
        self.min_quality = min_quality
        self.auto_validate = auto_validate
        self._entries: List[FeedbackEntry] = []
    
    def collect(
        self,
        file_id: str,
        face_id: int,
        predicted_type: str,
        predicted_confidence: float,
        corrected_type: str,
        user_id: Optional[str] = None,
        quality: FeedbackQuality = FeedbackQuality.MEDIUM,
        features: Optional[Dict[str, Any]] = None,
    ) -> FeedbackEntry:
        """
        收集反馈
        
        Args:
            file_id: 文件ID
            face_id: 面ID
            predicted_type: 预测的类型
            predicted_confidence: 预测置信度
            corrected_type: 用户修正的类型
            user_id: 用户ID
            quality: 反馈质量
            features: 特征
            
        Returns:
            反馈条目
        """
        # 验证反馈
        if quality.value < self.min_quality.value and self.auto_validate:
            logger.warning(f"Feedback quality below threshold: {quality}")
        
        entry = FeedbackEntry(
            entry_id=self._generate_id(file_id, face_id),
            file_id=file_id,
            face_id=face_id,
            predicted_type=predicted_type,
            predicted_confidence=predicted_confidence,
            corrected_type=corrected_type,
            correct=predicted_type == corrected_type,
            user_id=user_id,
            quality=quality,
            features=features,
        )
        
        self._entries.append(entry)
        logger.info(f"Collected feedback for {file_id}:{face_id} - {predicted_type} -> {corrected_type}")
        
        return entry
    
    def collect_batch(
        self,
        feedbacks: List[Dict[str, Any]],
    ) -> List[FeedbackEntry]:
        """批量收集反馈"""
        entries = []
        for fb in feedbacks:
            entry = self.collect(
                file_id=fb["file_id"],
                face_id=fb["face_id"],
                predicted_type=fb["predicted_type"],
                predicted_confidence=fb.get("predicted_confidence", 0.5),
                corrected_type=fb["corrected_type"],
                user_id=fb.get("user_id"),
                quality=FeedbackQuality(fb.get("quality", "medium")),
                features=fb.get("features"),
            )
            entries.append(entry)
        return entries
    
    def get_statistics(self) -> FeedbackStats:
        """获取统计信息"""
        stats = FeedbackStats()
        stats.total_entries = len(self._entries)
        
        for entry in self._entries:
            if entry.correct:
                stats.correct_predictions += 1
            else:
                stats.incorrect_predictions += 1
            
            # 按类型统计
            if entry.predicted_type not in stats.by_type:
                stats.by_type[entry.predicted_type] = {"correct": 0, "incorrect": 0}
            
            if entry.correct:
                stats.by_type[entry.predicted_type]["correct"] += 1
            else:
                stats.by_type[entry.predicted_type]["incorrect"] += 1
            
            # 按置信度统计
            conf_range = self._get_confidence_range(entry.predicted_confidence)
            if conf_range not in stats.by_confidence:
                stats.by_confidence[conf_range] = []
            stats.by_confidence[conf_range].append(
                1.0 if entry.correct else 0.0
            )
            
            # 质量分布
            q = entry.quality.value
            stats.quality_distribution[q] = stats.quality_distribution.get(q, 0) + 1
        
        return stats
    
    def get_entries(
        self,
        file_id: Optional[str] = None,
        face_id: Optional[int] = None,
        quality: Optional[FeedbackQuality] = None,
        limit: int = 100,
    ) -> List[FeedbackEntry]:
        """获取反馈条目"""
        filtered = self._entries
        
        if file_id:
            filtered = [e for e in filtered if e.file_id == file_id]
        
        if face_id is not None:
            filtered = [e for e in filtered if e.face_id == face_id]
        
        if quality:
            filtered = [e for e in filtered if e.quality == quality]
        
        return filtered[:limit]
    
    def clear_old_entries(self, days: int = 30):
        """清理旧条目"""
        cutoff = datetime.utcnow() - timedelta(days=days)
        self._entries = [
            e for e in self._entries
            if e.timestamp > cutoff
        ]
        logger.info(f"Cleared feedback entries older than {days} days")
    
    def _generate_id(self, file_id: str, face_id: int) -> str:
        """生成唯一ID"""
        data = f"{file_id}:{face_id}:{time.time()}"
        return hashlib.md5(data.encode()).hexdigest()[:16]
    
    def _get_confidence_range(self, confidence: float) -> str:
        """获取置信度范围"""
        if confidence >= 0.9:
            return "0.9-1.0"
        elif confidence >= 0.7:
            return "0.7-0.9"
        elif confidence >= 0.5:
            return "0.5-0.7"
        else:
            return "0.0-0.5"


class FeedbackStore:
    """
    反馈存储
    
    持久化存储反馈数据。
    """
    
    def __init__(
        self,
        storage_path: str = "cache/feedback",
        max_memory_entries: int = 10000,
    ):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.max_memory_entries = max_memory_entries
        self._index: Dict[str, str] = {}  # entry_id -> file_path
    
    def save(self, entry: FeedbackEntry) -> str:
        """保存反馈条目"""
        # 生成文件路径
        date_str = entry.timestamp.strftime("%Y%m%d")
        file_path = self.storage_path / date_str / f"{entry.entry_id}.json"
        file_path.parent.mkdir(parents=True, exist_ok=True)
        
        # 写入文件
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(entry.to_dict(), f, ensure_ascii=False, indent=2)
        
        # 更新索引
        self._index[entry.entry_id] = str(file_path)
        
        return str(file_path)
    
    def load(self, entry_id: str) -> Optional[FeedbackEntry]:
        """加载反馈条目"""
        if entry_id not in self._index:
            # 尝试查找文件
            for date_dir in self.storage_path.iterdir():
                if date_dir.is_dir():
                    file_path = date_dir / f"{entry_id}.json"
                    if file_path.exists():
                        self._index[entry_id] = str(file_path)
                        break
            else:
                return None
        
        file_path = Path(self._index[entry_id])
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        return FeedbackEntry(
            entry_id=data["entry_id"],
            file_id=data["file_id"],
            face_id=data["face_id"],
            predicted_type=data["predicted_type"],
            predicted_confidence=data["predicted_confidence"],
            corrected_type=data["corrected_type"],
            correct=data["correct"],
            user_id=data.get("user_id"),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            quality=FeedbackQuality(data.get("quality", "medium")),
            features=data.get("features"),
            context=data.get("context", {}),
        )
    
    def load_by_file(self, file_id: str) -> List[FeedbackEntry]:
        """按文件ID加载所有反馈"""
        entries = []
        
        for entry_id, file_path in self._index.items():
            if file_id in file_path:
                entry = self.load(entry_id)
                if entry and entry.file_id == file_id:
                    entries.append(entry)
        
        return entries
    
    def delete(self, entry_id: str):
        """删除反馈条目"""
        if entry_id in self._index:
            file_path = Path(self._index[entry_id])
            if file_path.exists():
                file_path.unlink()
            del self._index[entry_id]
    
    def rebuild_index(self):
        """重建索引"""
        self._index.clear()
        
        for date_dir in self.storage_path.iterdir():
            if date_dir.is_dir():
                for file_path in date_dir.glob("*.json"):
                    entry_id = file_path.stem
                    self._index[entry_id] = str(file_path)
        
        logger.info(f"Rebuilt index with {len(self._index)} entries")


class OnlineLearner:
    """
    在线学习器
    
    使用反馈数据增量更新模型。
    """
    
    def __init__(
        self,
        learning_rate: float = 0.01,
        min_samples: int = 10,
        max_samples: int = 10000,
    ):
        self.learning_rate = learning_rate
        self.min_samples = min_samples
        self.max_samples = max_samples
        
        self._training_data: Dict[str, List[Tuple[Dict, str]]] = defaultdict(list)
        self._model_weights: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))
    
    def add_feedback(self, entry: FeedbackEntry):
        """添加反馈到训练数据"""
        if entry.features is None:
            logger.warning(f"Entry {entry.entry_id} has no features, skipping")
            return
        
        key = f"{entry.predicted_type}_{entry.corrected_type}"
        self._training_data[key].append((entry.features, entry.corrected_type))
        
        # 限制样本数量
        if len(self._training_data[key]) > self.max_samples:
            self._training_data[key].pop(0)
    
    def train(self, component_type: str) -> bool:
        """
        训练特定组件类型的模型
        
        Args:
            component_type: 组件类型
            
        Returns:
            是否训练成功
        """
        # 收集相关数据
        all_data = []
        for key, data in self._training_data.items():
            if component_type in key:
                all_data.extend(data)
        
        if len(all_data) < self.min_samples:
            logger.info(f"Not enough samples for {component_type}: {len(all_data)} < {self.min_samples}")
            return False
        
        # 更新权重（简化实现）
        for features, label in all_data:
            if isinstance(features, dict):
                for feature_name, feature_value in features.items():
                    if isinstance(feature_value, (int, float)):
                        current_weight = self._model_weights[component_type][feature_name]
                        # 根据正确性调整权重
                        adjustment = self.learning_rate if label == component_type else -self.learning_rate * 0.5
                        self._model_weights[component_type][feature_name] = current_weight + adjustment * feature_value
        
        logger.info(f"Trained model for {component_type} with {len(all_data)} samples")
        return True
    
    def train_all(self) -> Dict[str, bool]:
        """训练所有组件类型"""
        results = {}
        
        # 获取所有唯一类型
        all_types = set()
        for key in self._training_data:
            parts = key.split("_")
            all_types.update(parts)
        
        for comp_type in all_types:
            results[comp_type] = self.train(comp_type)
        
        return results
    
    def get_weights(self, component_type: str) -> Dict[str, float]:
        """获取权重"""
        return dict(self._model_weights[component_type])
    
    def predict(
        self,
        features: Dict[str, float],
        component_types: List[str],
    ) -> Tuple[str, float]:
        """
        使用学习到的权重进行预测
        
        Args:
            features: 特征字典
            component_types: 候选类型列表
            
        Returns:
            (预测类型, 置信度)
        """
        scores = {}
        
        for comp_type in component_types:
            weights = self._model_weights.get(comp_type, {})
            score = sum(
                weights.get(name, 0) * value
                for name, value in features.items()
                if isinstance(value, (int, float))
            )
            scores[comp_type] = score
        
        if not scores:
            return component_types[0] if component_types else "unknown", 0.5
        
        # 转换为概率
        max_score = max(abs(s) for s in scores.values()) if scores else 1
        if max_score > 0:
            scores = {k: (v / max_score + 1) / 2 for k, v in scores.items()}
        
        best_type = max(scores.items(), key=lambda x: x[1])[0]
        confidence = max(0.5, min(0.95, scores[best_type]))
        
        return best_type, confidence
    
    def save(self, file_path: str):
        """保存模型"""
        data = {
            "learning_rate": self.learning_rate,
            "min_samples": self.min_samples,
            "max_samples": self.max_samples,
            "weights": dict(self._model_weights),
        }
        
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        
        logger.info(f"Saved online learner to {file_path}")
    
    def load(self, file_path: str):
        """加载模型"""
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        
        self.learning_rate = data.get("learning_rate", self.learning_rate)
        self.min_samples = data.get("min_samples", self.min_samples)
        self.max_samples = data.get("max_samples", self.max_samples)
        
        for comp_type, weights in data.get("weights", {}).items():
            self._model_weights[comp_type] = defaultdict(float, weights)
        
        logger.info(f"Loaded online learner from {file_path}")


class ABTestFramework:
    """
    A/B 测试框架
    
    用于比较不同模型版本的效果。
    """
    
    def __init__(self):
        self.experiments: Dict[str, Dict[str, Any]] = {}
        self.results: Dict[str, List[FeedbackEntry]] = defaultdict(list)
    
    def create_experiment(
        self,
        name: str,
        model_a: str,
        model_b: str,
        traffic_split: float = 0.5,
    ) -> str:
        """
        创建A/B测试实验
        
        Args:
            name: 实验名称
            model_a: 模型A的标识
            model_b: 模型B的标识
            traffic_split: 流量分配给A的比例
            
        Returns:
            实验ID
        """
        experiment_id = f"exp_{name}_{int(time.time())}"
        
        self.experiments[experiment_id] = {
            "name": name,
            "model_a": model_a,
            "model_b": model_b,
            "traffic_split": traffic_split,
            "created_at": datetime.utcnow().isoformat(),
            "status": "running",
        }
        
        logger.info(f"Created A/B test experiment: {experiment_id}")
        return experiment_id
    
    def record_feedback(
        self,
        experiment_id: str,
        model: str,
        entry: FeedbackEntry,
    ):
        """记录反馈"""
        if experiment_id not in self.experiments:
            logger.warning(f"Unknown experiment: {experiment_id}")
            return
        
        self.results[experiment_id].append(entry)
    
    def get_results(self, experiment_id: str) -> Dict[str, Any]:
        """获取实验结果"""
        if experiment_id not in self.experiments:
            return {}
        
        entries = self.results[experiment_id]
        
        model_a = self.experiments[experiment_id]["model_a"]
        model_b = self.experiments[experiment_id]["model_b"]
        
        model_a_correct = sum(1 for e in entries if e.context.get("model") == model_a and e.correct)
        model_b_correct = sum(1 for e in entries if e.context.get("model") == model_b and e.correct)
        
        model_a_total = sum(1 for e in entries if e.context.get("model") == model_a)
        model_b_total = sum(1 for e in entries if e.context.get("model") == model_b)
        
        return {
            "experiment_id": experiment_id,
            "model_a_accuracy": model_a_correct / max(model_a_total, 1),
            "model_b_accuracy": model_b_correct / max(model_b_total, 1),
            "model_a_samples": model_a_total,
            "model_b_samples": model_b_total,
            "total_samples": len(entries),
        }
    
    def conclude_experiment(self, experiment_id: str) -> Optional[str]:
        """结束实验并选择获胜模型"""
        results = self.get_results(experiment_id)
        
        if not results:
            return None
        
        self.experiments[experiment_id]["status"] = "concluded"
        
        if results["model_a_accuracy"] > results["model_b_accuracy"]:
            winner = self.experiments[experiment_id]["model_a"]
        else:
            winner = self.experiments[experiment_id]["model_b"]
        
        improvement = abs(results["model_a_accuracy"] - results["model_b_accuracy"])
        
        logger.info(
            f"Experiment {experiment_id} concluded. Winner: {winner}, "
            f"improvement: {improvement:.2%}"
        )
        
        return winner
