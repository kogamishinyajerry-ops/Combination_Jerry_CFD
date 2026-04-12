"""
CAD 组件识别规则引擎

提供可配置的、基于规则的组件识别系统。
"""

import logging
import yaml
import copy
from typing import Any, Dict, List, Optional, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from datetime import datetime

from ..exceptions import (
    CADProcessingError,
    RecognitionError,
    CADSeverity,
)

logger = logging.getLogger(__name__)


class ConditionOperator(Enum):
    """条件操作符"""
    EQ = "=="          # 等于
    NE = "!="          # 不等于
    GT = ">"           # 大于
    GE = ">="          # 大于等于
    LT = "<"           # 小于
    LE = "<="          # 小于等于
    IN = "in"          # 包含于
    NOT_IN = "not_in"  # 不包含于
    CONTAINS = "contains"      # 包含
    STARTS_WITH = "starts_with"  # 开始于
    ENDS_WITH = "ends_with"      # 结束于
    MATCHES = "matches"    # 正则匹配
    BETWEEN = "between"  # 在区间内


class LogicalOperator(Enum):
    """逻辑操作符"""
    AND = "and"
    OR = "or"
    NOT = "not"


class MergeStrategy(Enum):
    """结果合并策略"""
    FIRST = "first"           # 取第一个匹配结果
    HIGHEST_PRIORITY = "highest_priority"  # 取最高优先级
    HIGHEST_CONFIDENCE = "highest_confidence"  # 取最高置信度
    ALL = "all"               # 返回所有结果
    WEIGHTED = "weighted"     # 加权合并


@dataclass
class RuleCondition:
    """规则条件"""
    feature: str              # 特征名称
    operator: ConditionOperator  # 操作符
    value: Any                # 比较值
    weight: float = 1.0       # 权重
    
    def evaluate(self, feature_value: Any) -> bool:
        """评估条件"""
        try:
            if self.operator == ConditionOperator.EQ:
                return feature_value == self.value
            elif self.operator == ConditionOperator.NE:
                return feature_value != self.value
            elif self.operator == ConditionOperator.GT:
                return feature_value > self.value
            elif self.operator == ConditionOperator.GE:
                return feature_value >= self.value
            elif self.operator == ConditionOperator.LT:
                return feature_value < self.value
            elif self.operator == ConditionOperator.LE:
                return feature_value <= self.value
            elif self.operator == ConditionOperator.IN:
                return feature_value in self.value
            elif self.operator == ConditionOperator.NOT_IN:
                return feature_value not in self.value
            elif self.operator == ConditionOperator.CONTAINS:
                return self.value in feature_value
            elif self.operator == ConditionOperator.BETWEEN:
                if isinstance(self.value, (list, tuple)) and len(self.value) == 2:
                    return self.value[0] <= feature_value <= self.value[1]
                return False
            else:
                return False
        except:
            return False


@dataclass
class RuleAction:
    """规则动作"""
    type: str                 # 动作类型: classify, tag, skip, etc.
    component: Optional[str] = None     # 组件类型
    confidence: float = 0.8   # 置信度
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Rule:
    """识别规则"""
    name: str                 # 规则名称
    category: str = "general" # 规则类别
    priority: int = 10        # 优先级 (越高越优先)
    enabled: bool = True      # 是否启用
    
    # 条件
    conditions: List[RuleCondition] = field(default_factory=list)
    logical_operator: LogicalOperator = LogicalOperator.AND
    
    # 动作
    actions: List[RuleAction] = field(default_factory=list)
    
    # 元数据
    description: str = ""
    tags: List[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    
    def evaluate(
        self,
        features: Dict[str, Any],
        context: Optional[Dict] = None,
    ) -> bool:
        """评估规则条件"""
        if not self.enabled or not self.conditions:
            return False
        
        results = []
        for condition in self.conditions:
            feature_value = features.get(condition.feature)
            results.append(condition.evaluate(feature_value))
        
        if self.logical_operator == LogicalOperator.AND:
            return all(results)
        elif self.logical_operator == LogicalOperator.OR:
            return any(results)
        elif self.logical_operator == LogicalOperator.NOT:
            return not any(results)
        
        return False


@dataclass
class RuleMatchResult:
    """规则匹配结果"""
    rule_name: str
    matched: bool
    actions: List[RuleAction]
    confidence: float
    evaluation_time: float = 0.0
    failed_conditions: List[str] = field(default_factory=list)


@dataclass
class RuleEngineConfig:
    """规则引擎配置"""
    merge_strategy: MergeStrategy = MergeStrategy.HIGHEST_PRIORITY
    max_results: int = 10
    enable_caching: bool = True
    cache_ttl: int = 3600
    rule_files: List[str] = field(default_factory=list)


class RuleValidationError(CADProcessingError):
    """规则验证错误"""
    pass


class RuleValidator:
    """规则验证器"""
    
    @staticmethod
    def validate(rule: Rule) -> List[str]:
        """验证规则，返回错误列表"""
        errors = []
        
        if not rule.name:
            errors.append("Rule name is required")
        
        if not rule.conditions:
            errors.append(f"Rule '{rule.name}' has no conditions")
        
        if not rule.actions:
            errors.append(f"Rule '{rule.name}' has no actions")
        
        for i, condition in enumerate(rule.conditions):
            if not condition.feature:
                errors.append(f"Condition {i} in rule '{rule.name}' has no feature")
            
            if condition.operator == ConditionOperator.BETWEEN:
                if not isinstance(condition.value, (list, tuple)) or len(condition.value) != 2:
                    errors.append(f"Condition {i} in rule '{rule.name}' has invalid between value")
        
        for i, action in enumerate(rule.actions):
            if action.type == "classify" and not action.component:
                errors.append(f"Action {i} in rule '{rule.name}' is classify but has no component")
            
            if not 0 <= action.confidence <= 1:
                errors.append(f"Action {i} in rule '{rule.name}' has invalid confidence")
        
        return errors
    
    @staticmethod
    def validate_rule_set(rules: List[Rule]) -> List[str]:
        """验证规则集"""
        errors = []
        names = set()
        
        for rule in rules:
            errors.extend(RuleValidator.validate(rule))
            
            if rule.name in names:
                errors.append(f"Duplicate rule name: '{rule.name}'")
            names.add(rule.name)
        
        return errors


@dataclass
class RuleSet:
    """规则集"""
    name: str
    rules: List[Rule] = field(default_factory=list)
    description: str = ""
    version: str = "1.0"
    
    def add_rule(self, rule: Rule):
        """添加规则"""
        self.rules.append(rule)
    
    def get_rules_by_category(self, category: str) -> List[Rule]:
        """按类别获取规则"""
        return [r for r in self.rules if r.category == category]
    
    def get_enabled_rules(self) -> List[Rule]:
        """获取启用的规则"""
        return [r for r in self.rules if r.enabled]
    
    def sort_by_priority(self) -> List[Rule]:
        """按优先级排序"""
        return sorted(self.rules, key=lambda r: r.priority, reverse=True)


class CADRuleEngine:
    """
    CAD 规则引擎
    
    基于可配置规则识别 CAD 组件。
    """
    
    def __init__(self, config: Optional[RuleEngineConfig] = None):
        self.config = config or RuleEngineConfig()
        self.rule_sets: Dict[str, RuleSet] = {}
        self._feature_extractors: Dict[str, Callable] = {}
        self._cache: Dict[str, Any] = {}
        
        # 注册默认特征提取器
        self._register_default_extractors()
    
    def load_rules_from_yaml(self, yaml_path: str) -> RuleSet:
        """从 YAML 文件加载规则"""
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        
        rules = []
        for rule_data in data.get("rules", []):
            rule = self._parse_rule(rule_data)
            rules.append(rule)
        
        rule_set = RuleSet(
            name=data.get("name", Path(yaml_path).stem),
            rules=rules,
            description=data.get("description", ""),
            version=data.get("version", "1.0"),
        )
        
        # 验证规则
        errors = RuleValidator.validate_rule_set(rules)
        if errors:
            logger.warning(f"Rule validation errors: {errors}")
        
        self.rule_sets[rule_set.name] = rule_set
        return rule_set
    
    def add_rule_set(self, rule_set: RuleSet):
        """添加规则集"""
        self.rule_sets[rule_set.name] = rule_set
    
    def add_rule(self, rule: Rule, rule_set: str = "default"):
        """添加单个规则"""
        if rule_set not in self.rule_sets:
            self.rule_sets[rule_set] = RuleSet(name=rule_set)
        self.rule_sets[rule_set].add_rule(rule)
    
    def evaluate(
        self,
        shape,
        context: Optional[Dict] = None,
        rule_set: Optional[str] = None,
    ) -> List[RuleMatchResult]:
        """评估所有规则"""
        # 提取特征
        features = self._extract_features(shape, context)
        
        # 获取规则
        if rule_set:
            rules_to_eval = self.rule_sets.get(rule_set, RuleSet(name="")).get_enabled_rules()
        else:
            rules_to_eval = []
            for rs in self.rule_sets.values():
                rules_to_eval.extend(rs.get_enabled_rules())
        
        # 评估规则
        results = []
        for rule in rules_to_eval:
            result = self._evaluate_rule(rule, features, context)
            results.append(result)
        
        # 按策略合并结果
        return self._merge_results(results)
    
    def evaluate_single(
        self,
        rule: Rule,
        shape,
        context: Optional[Dict] = None,
    ) -> RuleMatchResult:
        """评估单个规则"""
        features = self._extract_features(shape, context)
        return self._evaluate_rule(rule, features, context)
    
    def reload_rules(self, rule_set: str):
        """重新加载规则集"""
        if rule_set in self.rule_sets:
            # 重新从文件加载
            pass
    
    def get_statistics(self) -> Dict[str, Any]:
        """获取统计信息"""
        total_rules = sum(len(rs.rules) for rs in self.rule_sets.values())
        enabled_rules = sum(len(rs.get_enabled_rules()) for rs in self.rule_sets.values())
        
        return {
            "rule_sets": len(self.rule_sets),
            "total_rules": total_rules,
            "enabled_rules": enabled_rules,
            "rule_set_names": list(self.rule_sets.keys()),
        }
    
    def _extract_features(self, shape, context: Optional[Dict]) -> Dict[str, Any]:
        """提取特征"""
        features = {}
        
        # 使用注册的特征提取器
        for name, extractor in self._feature_extractors.items():
            try:
                features[name] = extractor(shape, context)
            except Exception as e:
                logger.debug(f"Feature extractor '{name}' failed: {e}")
        
        return features
    
    def _evaluate_rule(
        self,
        rule: Rule,
        features: Dict[str, Any],
        context: Optional[Dict],
    ) -> RuleMatchResult:
        """评估单个规则"""
        import time
        start_time = time.time()
        
        matched = rule.evaluate(features, context)
        
        result = RuleMatchResult(
            rule_name=rule.name,
            matched=matched,
            actions=rule.actions if matched else [],
            confidence=max([a.confidence for a in rule.actions], default=0.5),
            evaluation_time=time.time() - start_time,
        )
        
        if not matched:
            result.failed_conditions = [
                c.feature for c in rule.conditions
                if not c.evaluate(features.get(c.feature))
            ]
        
        return result
    
    def _merge_results(
        self,
        results: List[RuleMatchResult],
    ) -> List[RuleMatchResult]:
        """合并结果"""
        # 过滤未匹配的结果
        matched = [r for r in results if r.matched]
        
        if not matched:
            return matched
        
        strategy = self.config.merge_strategy
        
        if strategy == MergeStrategy.FIRST:
            return matched[:1] if matched else []
        
        elif strategy == MergeStrategy.HIGHEST_PRIORITY:
            # 这里简化处理，按规则顺序
            return matched[:self.config.max_results]
        
        elif strategy == MergeStrategy.HIGHEST_CONFIDENCE:
            matched.sort(key=lambda r: r.confidence, reverse=True)
            return matched[:self.config.max_results]
        
        elif strategy == MergeStrategy.ALL:
            return matched[:self.config.max_results]
        
        return matched[:self.config.max_results]
    
    def _parse_rule(self, data: Dict) -> Rule:
        """解析规则数据"""
        conditions = []
        for cond_data in data.get("conditions", []):
            condition = RuleCondition(
                feature=cond_data["feature"],
                operator=ConditionOperator(cond_data.get("operator", "==")),
                value=cond_data["value"],
                weight=cond_data.get("weight", 1.0),
            )
            conditions.append(condition)
        
        actions = []
        for action_data in data.get("actions", []):
            action = RuleAction(
                type=action_data["type"],
                component=action_data.get("component"),
                confidence=action_data.get("confidence", 0.8),
                metadata=action_data.get("metadata", {}),
            )
            actions.append(action)
        
        return Rule(
            name=data["name"],
            category=data.get("category", "general"),
            priority=data.get("priority", 10),
            enabled=data.get("enabled", True),
            conditions=conditions,
            logical_operator=LogicalOperator(data.get("logical_operator", "and")),
            actions=actions,
            description=data.get("description", ""),
            tags=data.get("tags", []),
        )
    
    def _register_default_extractors(self):
        """注册默认特征提取器"""
        
        def extract_volume(shape, ctx):
            return max(shape.Volume(), 1e-10)
        
        def extract_surface_area(shape, ctx):
            return max(shape.Area(), 1e-10)
        
        def extract_face_count(shape, ctx):
            try:
                from OCP.TopExp import TopExp_Explorer
                from OCP.TopAbs import TopAbs_FACE
                return sum(1 for _ in TopExp_Explorer(shape, TopAbs_FACE))
            except:
                return 0
        
        def extract_aspect_ratio(shape, ctx):
            bbox = shape.BoundingBox()
            size_x = bbox.xmax - bbox.xmin
            size_y = bbox.ymax - bbox.ymin
            size_z = bbox.zmax - bbox.zmin
            max_size = max(size_x, size_y, size_z, 1e-10)
            return max_size / min(size_x, size_y, size_z, 1e-10)
        
        def extract_position(shape, ctx):
            bbox = shape.BoundingBox()
            return {
                "x": (bbox.xmin + bbox.xmax) / 2,
                "y": (bbox.ymin + bbox.ymax) / 2,
                "z": (bbox.zmin + bbox.zmax) / 2,
            }
        
        def extract_solid_count(shape, ctx):
            try:
                from OCP.TopExp import TopExp_Explorer
                from OCP.TopAbs import TopAbs_SOLID
                return sum(1 for _ in TopExp_Explorer(shape, TopAbs_SOLID))
            except:
                return 0
        
        self._feature_extractors = {
            "volume": extract_volume,
            "surface_area": extract_surface_area,
            "face_count": extract_face_count,
            "aspect_ratio": extract_aspect_ratio,
            "position": extract_position,
            "solid_count": extract_solid_count,
        }


def load_rules_from_yaml(yaml_path: str) -> RuleSet:
    """便捷函数：从 YAML 加载规则"""
    engine = CADRuleEngine()
    return engine.load_rules_from_yaml(yaml_path)


def get_default_rules() -> RuleSet:
    """获取默认规则集"""
    rules_data = [
        {
            "name": "wing_detection",
            "category": "aerospace",
            "priority": 10,
            "description": "检测机翼组件",
            "conditions": [
                {"feature": "aspect_ratio", "operator": ">", "value": 5.0},
                {"feature": "face_count", "operator": ">", "value": 100},
                {"feature": "volume", "operator": ">", "value": 0.001},
            ],
            "actions": [
                {"type": "classify", "component": "wing", "confidence": 0.85},
            ],
        },
        {
            "name": "fuselage_detection",
            "category": "aerospace",
            "priority": 10,
            "description": "检测机身组件",
            "conditions": [
                {"feature": "aspect_ratio", "operator": ">", "value": 3.0},
                {"feature": "face_count", "operator": ">", "value": 200},
                {"feature": "volume", "operator": ">", "value": 0.1},
            ],
            "actions": [
                {"type": "classify", "component": "fuselage", "confidence": 0.9},
            ],
        },
        {
            "name": "engine_detection",
            "category": "aerospace",
            "priority": 8,
            "description": "检测发动机/引擎组件",
            "conditions": [
                {"feature": "solid_count", "operator": ">", "value": 1},
                {"feature": "face_count", "operator": ">", "value": 50},
                {"feature": "volume", "operator": "<", "value": 0.01},
            ],
            "actions": [
                {"type": "classify", "component": "engine", "confidence": 0.8},
            ],
        },
    ]
    
    rule_set = RuleSet(name="default", description="Default CAD recognition rules")
    
    for data in rules_data:
        conditions = [
            RuleCondition(
                feature=c["feature"],
                operator=ConditionOperator(c["operator"]),
                value=c["value"],
            )
            for c in data["conditions"]
        ]
        
        actions = [
            RuleAction(
                type=a["type"],
                component=a.get("component"),
                confidence=a.get("confidence", 0.8),
            )
            for a in data["actions"]
        ]
        
        rule_set.add_rule(Rule(
            name=data["name"],
            category=data["category"],
            priority=data["priority"],
            description=data["description"],
            conditions=conditions,
            actions=actions,
        ))
    
    return rule_set


def get_aerospace_rules() -> RuleSet:
    """获取航空航天专用规则"""
    return get_default_rules()


def get_automotive_rules() -> RuleSet:
    """获取汽车工业专用规则"""
    rule_set = RuleSet(name="automotive", description="Automotive CAD recognition rules")
    
    # 添加汽车相关规则
    # 车身、底盘、车轮等
    
    return rule_set
