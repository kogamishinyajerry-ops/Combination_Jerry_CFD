"""
CAD 处理模块

提供 CAD 文件的加载、解析、验证、修复、识别和边界条件推断功能。
"""

# 异常系统
from .exceptions import (
    CADSeverity,
    CADLocation,
    CADProcessingError,
    FileFormatError,
    FileCorruptionError,
    GeometryCorruptionError,
    TopologyError,
    RecognitionError,
    MemoryLimitError,
    TimeoutError as CADTimeoutError,
    ValidationError,
    CADErrorSummary,
)

# 诊断系统
from .diagnostics import (
    DiagnosticLevel,
    FileDiagnostics,
    GeometryDiagnostics,
    ProcessingDiagnostics,
    CADDiagnosticReport,
    CADDiagnosticEngine,
    diagnose_cad_file,
    diagnose_cad_geometry,
)

# 恢复机制
from .recovery import (
    RecoveryStrategy,
    RecoveryAction,
    RecoveryResult,
    RecoveryLevel,
    CADRecoveryManager,
    TolerantCADProcessor,
    with_cad_recovery,
    TolerantProcessingConfig,
)

# 质量系统
from .quality import (
    QualityGrade,
    QualityMetric,
    GeometryQualityScore,
    GeometryQualityScorer,
    get_quality_grade,
    score_geometry_quality,
    RepairAction as QualityRepairAction,
    RepairStep,
    RepairResult as QualityRepairResult,
    AutoRepairPipeline,
    auto_repair_geometry,
)

# 处理系统
from .processing import (
    SpatialPartition,
    IncrementalLoader,
    ChunkedProcessor,
    MemoryManager,
    Chunk,
    PartitionResult,
    PartitionMethod,
    MemoryStats,
    process_large_file,
    partition_shape,
    ParallelExecutor,
    ParallelFaceAnalyzer,
    ParallelComponentRecognizer,
    BatchProcessor,
)

# 缓存系统
from .cache import (
    CacheLevel,
    InMemoryCache,
    RedisCache,
    DiskCache,
    CADCacheManager,
    CacheKeyGenerator,
    cad_cache,
)

# 识别系统
from .recognition import (
    Rule,
    RuleCondition,
    RuleAction,
    CADRuleEngine,
    GeometryFeatureExtractor,
    MLComponentClassifier,
    ModelType,
    ContextInferenceEngine,
    get_default_rules,
)

# 边界条件系统
from .boundary import (
    BoundaryType,
    BoundaryFeatureExtractor,
    BoundaryTypePredictor,
    BCTemplateLibrary,
    TemplateMatcher,
    AircraftType,
    FeedbackCollector,
    OnlineLearner,
)

__all__ = [
    # 异常
    "CADSeverity",
    "CADLocation",
    "CADProcessingError",
    "FileFormatError",
    "FileCorruptionError",
    "GeometryCorruptionError",
    "TopologyError",
    "RecognitionError",
    "MemoryLimitError",
    "CADTimeoutError",
    "ValidationError",
    "CADErrorSummary",
    # 诊断
    "DiagnosticLevel",
    "FileDiagnostics",
    "GeometryDiagnostics",
    "CADDiagnosticReport",
    "CADDiagnosticEngine",
    "diagnose_cad_file",
    "diagnose_cad_geometry",
    # 恢复
    "RecoveryStrategy",
    "RecoveryAction",
    "RecoveryResult",
    "CADRecoveryManager",
    "with_cad_recovery",
    # 质量
    "QualityGrade",
    "GeometryQualityScore",
    "GeometryQualityScorer",
    "score_geometry_quality",
    "AutoRepairPipeline",
    "auto_repair_geometry",
    # 处理
    "SpatialPartition",
    "ChunkedProcessor",
    "MemoryManager",
    "ParallelExecutor",
    # 缓存
    "CADCacheManager",
    "cad_cache",
    # 识别
    "CADRuleEngine",
    "MLComponentClassifier",
    "ContextInferenceEngine",
    # 边界条件
    "BoundaryTypePredictor",
    "BCTemplateLibrary",
    "FeedbackCollector",
]
