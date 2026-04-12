"""
CAD 边界条件推断模块

提供智能边界条件预测、模板管理和反馈学习功能。
"""

from .predictor import (
    BoundaryFeatureExtractor,
    BoundaryTypePredictor,
    BoundaryParameterEstimator,
    BoundaryType,
    BoundaryPrediction,
)

from .templates import (
    BCTemplate,
    BCTemplateLibrary,
    TemplateMatcher,
    AircraftType,
    get_default_library,
)

from .feedback import (
    FeedbackCollector,
    FeedbackStore,
    OnlineLearner,
    FeedbackEntry,
    FeedbackQuality,
)

__all__ = [
    # Predictor
    "BoundaryFeatureExtractor",
    "BoundaryTypePredictor",
    "BoundaryParameterEstimator",
    "BoundaryType",
    "BoundaryPrediction",
    # Templates
    "BCTemplate",
    "BCTemplateLibrary",
    "TemplateMatcher",
    "AircraftType",
    "get_default_library",
    # Feedback
    "FeedbackCollector",
    "FeedbackStore",
    "OnlineLearner",
    "FeedbackEntry",
    "FeedbackQuality",
]
