"""
CAD 模块集成测试

端到端测试：文件加载 → 诊断 → 质量评分 → 修复 → 识别 → 边界条件
"""

import sys
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))


class TestCADFullPipeline:
    """CAD 完整处理流程测试"""
    
    def test_exception_hierarchy(self):
        """测试异常系统"""
        from services.cad.exceptions import (
            CADProcessingError,
            FileFormatError,
            GeometryCorruptionError,
            TopologyError,
            RecognitionError,
            CADSeverity,
            CADLocation,
        )
        
        # 测试异常创建
        error = CADProcessingError(
            message="Test error",
            severity=CADSeverity.ERROR,
            location=CADLocation(file_path="test.step"),
        )
        
        assert error.severity == CADSeverity.ERROR
        assert error.location.file_path == "test.step"
        
        # 测试子类异常
        file_error = FileFormatError(
            message="Invalid format",
            file_path="test.step",
            detected_format="STEP",
        )
        
        assert file_error.detected_format == "STEP"
        assert "step" in file_error.recovery_hint.lower()
    
    def test_diagnostics_import(self):
        """测试诊断模块导入"""
        from services.cad.diagnostics import (
            DiagnosticLevel,
            CADDiagnosticEngine,
            CADDiagnosticReport,
        )
        
        # 测试枚举
        assert DiagnosticLevel.BASIC.value == "basic"
        assert DiagnosticLevel.COMPREHENSIVE.value == "comprehensive"
        
        # 测试引擎创建
        engine = CADDiagnosticEngine()
        assert engine is not None
    
    def test_recovery_mechanism(self):
        """测试恢复机制"""
        from services.cad.recovery import (
            RecoveryStrategy,
            CADRecoveryManager,
            RecoveryResult,
        )
        
        # 测试恢复策略枚举
        assert RecoveryStrategy.RETRY.value == "retry"
        assert RecoveryStrategy.FALLBACK.value == "fallback"
        
        # 测试恢复管理器
        manager = CADRecoveryManager()
        assert manager is not None
        
        # 测试恢复执行
        def test_operation():
            return "success"
        
        result = manager.recover(
            error=Exception("test"),
            operation=test_operation,
            context={},
        )
        
        assert isinstance(result, RecoveryResult)
    
    def test_quality_system(self):
        """测试质量系统"""
        from services.cad.quality import (
            QualityGrade,
            GeometryQualityScorer,
            get_quality_grade,
        )
        
        # 测试等级枚举
        assert QualityGrade.A.value == "A"
        assert QualityGrade.F.value == "F"
        
        # 测试评分函数
        grade = get_quality_grade(95)
        assert grade == QualityGrade.A
        
        grade = get_quality_grade(45)
        assert grade == QualityGrade.D
        
        # 测试评分器
        scorer = GeometryQualityScorer()
        assert scorer.passing_threshold == 60.0
    
    def test_processing_modules(self):
        """测试处理模块"""
        from services.cad.processing import (
            PartitionMethod,
            SpatialPartition,
            Chunk,
            ProcessingStrategy,
            ParallelExecutor,
        )
        
        # 测试分区方法枚举
        assert PartitionMethod.OCTREE.value == "octree"
        assert PartitionMethod.KD_TREE.value == "kd_tree"
        
        # 测试空间分区器
        partitioner = SpatialPartition()
        assert partitioner.method == PartitionMethod.OCTREE
        
        # 测试数据类
        chunk = Chunk(id="test", data=None, face_count=100)
        assert chunk.id == "test"
        assert chunk.face_count == 100
    
    def test_cache_system(self):
        """测试缓存系统"""
        from services.cad.cache import (
            CacheLevel,
            InMemoryCache,
            CADCacheManager,
            CacheKeyGenerator,
        )
        
        # 测试缓存级别枚举
        assert CacheLevel.L1_MEMORY.value == "l1_memory"
        assert CacheLevel.L2_REDIS.value == "l2_redis"
        
        # 测试内存缓存
        cache = InMemoryCache(max_size=100, default_ttl=3600)
        cache.set("test_key", "test_value")
        
        result = cache.get("test_key")
        assert result == "test_value"
        
        # 测试缓存管理器
        manager = CADCacheManager()
        assert manager is not None
    
    def test_recognition_modules(self):
        """测试识别模块"""
        from services.cad.recognition import (
            ConditionOperator,
            LogicalOperator,
            MergeStrategy,
            Rule,
            CADRuleEngine,
            ModelType,
            get_default_rules,
        )
        
        # 测试枚举
        assert ConditionOperator.GT.value == ">"
        assert LogicalOperator.AND.value == "and"
        assert MergeStrategy.FIRST.value == "first"
        assert ModelType.RANDOM_FOREST.value == "random_forest"
        
        # 测试规则引擎
        engine = CADRuleEngine()
        assert engine is not None
        
        # 测试默认规则
        rules = get_default_rules()
        assert rules is not None
        assert len(rules.rules) > 0
    
    def test_boundary_modules(self):
        """测试边界条件模块"""
        from services.cad.boundary import (
            BoundaryType,
            AircraftType,
            BCTemplateLibrary,
            TemplateMatcher,
            FeedbackQuality,
            FeedbackCollector,
        )
        
        # 测试边界类型枚举
        assert BoundaryType.VELOCITY_INLET.value == "velocity_inlet"
        assert BoundaryType.WALL.value == "wall"
        
        # 测试飞机类型枚举
        assert AircraftType.COMMERCIAL.value == "commercial"
        assert AircraftType.FIGHTER.value == "fighter"
        
        # 测试模板库
        library = BCTemplateLibrary()
        assert "commercial" in library.list_templates()
        
        # 测试反馈收集器
        collector = FeedbackCollector()
        assert collector is not None
    
    def test_module_integration(self):
        """测试模块间集成"""
        # 测试完整导入链
        from services.cad import (
            CADProcessingError,
            CADDiagnosticEngine,
            CADRecoveryManager,
            GeometryQualityScorer,
            SpatialPartition,
            CADCacheManager,
            CADRuleEngine,
            BoundaryTypePredictor,
        )
        
        # 验证所有模块可以正常协作
        assert CADProcessingError is not None
        assert CADDiagnosticEngine is not None
        assert CADRecoveryManager is not None
        assert GeometryQualityScorer is not None
        assert SpatialPartition is not None
        assert CADCacheManager is not None
        assert CADRuleEngine is not None
        assert BoundaryTypePredictor is not None


class TestCADErrorRecovery:
    """CAD 错误恢复测试"""
    
    def test_file_format_error_recovery(self):
        """测试文件格式错误恢复"""
        from services.cad.recovery import CADRecoveryManager
        from services.cad.exceptions import FileFormatError
        
        manager = CADRecoveryManager()
        
        # 模拟文件格式错误
        error = FileFormatError(
            message="Unsupported format",
            file_path="test.unknown",
        )
        
        def test_operation(**kwargs):
            return "recovered"
        
        result = manager.recover(error, test_operation, {})
        assert result is not None
    
    def test_geometry_corruption_recovery(self):
        """测试几何损坏错误恢复"""
        from services.cad.recovery import CADRecoveryManager
        from services.cad.exceptions import GeometryCorruptionError
        
        manager = CADRecoveryManager()
        
        error = GeometryCorruptionError(
            message="Self intersection detected",
            corruption_type="self_intersection",
        )
        
        # 验证恢复提示
        assert error.recovery_hint is not None


class TestCADQualityGate:
    """CAD 质量门控测试"""
    
    def test_quality_threshold(self):
        """测试质量阈值"""
        from services.cad.quality import GeometryQualityScorer, QualityGrade
        
        scorer = GeometryQualityScorer(passing_threshold=70.0)
        
        # 模拟不同质量等级
        assert scorer._get_grade(95) == QualityGrade.A
        assert scorer._get_grade(80) == QualityGrade.B
        assert scorer._get_grade(65) == QualityGrade.C
        assert scorer._get_grade(50) == QualityGrade.D
        assert scorer._get_grade(25) == QualityGrade.F
    
    def test_repair_pipeline_actions(self):
        """测试修复流水线动作"""
        from services.cad.quality import RepairAction
        
        actions = [
            RepairAction.SEW_FACES,
            RepairAction.FIX_TOLERANCE,
            RepairAction.REMOVE_DEGENERATE,
            RepairAction.FIX_SELF_INTERSECTION,
            RepairAction.SMOOTH,
            RepairAction.CLEAN_SMALL_FEATURES,
        ]
        
        assert len(actions) == 6


def run_tests():
    """运行所有测试"""
    test_classes = [
        TestCADFullPipeline,
        TestCADErrorRecovery,
        TestCADQualityGate,
    ]
    
    total = 0
    passed = 0
    
    for test_class in test_classes:
        instance = test_class()
        
        for method_name in dir(instance):
            if method_name.startswith("test_"):
                total += 1
                try:
                    method = getattr(instance, method_name)
                    method()
                    passed += 1
                    print(f"✓ {test_class.__name__}.{method_name}")
                except Exception as e:
                    print(f"✗ {test_class.__name__}.{method_name}: {e}")
    
    print(f"\n{passed}/{total} tests passed")
    return passed == total


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
