"""
CAD 组件识别模块

提供基于规则、机器学习和上下文推理的组件识别功能。
"""

from .rules import (
    # 规则定义
    Rule,
    RuleCondition,
    RuleAction,
    RuleSet,
    RuleMatchResult,
    RuleEngineConfig,

    # 规则引擎
    CADRuleEngine,

    # 操作符
    ConditionOperator,
    LogicalOperator,

    # 合并策略
    MergeStrategy,

    # 规则验证
    RuleValidator,

    # 预定义规则
    get_default_rules,
    get_aerospace_rules,
    get_automotive_rules,
)

from .ml_classifier import (
    GeometryFeatureExtractor,
    MLComponentClassifier,
    ModelType,
    FeatureVector,
    TrainingResult,
)

from .context import (
    SpatialRelationAnalyzer,
    HierarchyBuilder,
    ContextInferenceEngine,
    ConfidencePropagator,
    SpatialRelation,
    ComponentNode,
)

__all__ = [
    # 规则引擎
    "Rule",
    "RuleCondition",
    "RuleAction",
    "RuleSet",
    "RuleMatchResult",
    "RuleEngineConfig",
    "CADRuleEngine",
    "ConditionOperator",
    "LogicalOperator",
    "MergeStrategy",
    "RuleValidator",
    "get_default_rules",
    "get_aerospace_rules",
    "get_automotive_rules",
    # ML 分类器
    "GeometryFeatureExtractor",
    "MLComponentClassifier",
    "ModelType",
    "FeatureVector",
    "TrainingResult",
    # 上下文推理
    "SpatialRelationAnalyzer",
    "HierarchyBuilder",
    "ContextInferenceEngine",
    "ConfidencePropagator",
    "SpatialRelation",
    "ComponentNode",
]
