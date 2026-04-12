"""
Preprocessing Agent Optimizer

当预处理 Agent 已尽力但效果不佳时，使用 Ground Truth 进行调优。

工作原理：
1. 评估预处理 Agent 是否"已尽力"（高置信度、低识别率）
2. 如果是，揭示 Ground Truth 进行对比分析
3. 生成优化建议
4. 在下一轮迭代中应用改进
"""

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from pathlib import Path
from enum import Enum

logger = logging.getLogger(__name__)


class OptimizationCategory(Enum):
    """优化类别"""
    MERGE_THRESHOLD = "merge_threshold"      # 合并阈值调整
    SEGMENTATION = "segmentation"            # 分割算法优化
    FEATURE_DETECTION = "feature_detection"  # 特征检测优化
    POST_PROCESSING = "post_processing"      # 后处理优化
    TRAINING = "training"                    # 模型训练需求


@dataclass
class OptimizationSuggestion:
    """优化建议"""
    category: OptimizationCategory
    title: str
    description: str
    current_value: Any
    suggested_value: Any
    expected_improvement: float  # 0-1
    priority: int  # 1-10, 10 最高

    def __str__(self) -> str:
        return f"[{self.category.value}] {self.title}: {self.current_value} → {self.suggested_value}"


@dataclass
class ComparisonReport:
    """对比报告"""
    # 预处理结果
    preprocessing_components: int
    preprocessing_confidence: float
    preprocessing_coverage: float

    # Ground Truth
    ground_truth_components: int
    ground_truth_defects: Dict[str, int]
    ground_truth_quality: float

    # 差异分析
    missing_components: List[str] = field(default_factory=list)
    extra_components: List[str] = field(default_factory=list)
    misclassified: List[str] = field(default_factory=list)

    # 优化建议
    suggestions: List[OptimizationSuggestion] = field(default_factory=list)

    def get_summary(self) -> str:
        """获取摘要"""
        return (
            f"预处理: {self.preprocessing_components} 组件 "
            f"({self.preprocessing_confidence:.0%} 置信度)\n"
            f"Ground Truth: {self.ground_truth_components} 组件 "
            f"({self.ground_truth_quality:.0%} 质量)\n"
            f"优化建议: {len(self.suggestions)} 条"
        )


class PreprocessingOptimizer:
    """
    预处理优化器

    当预处理 Agent 表现不佳时，使用 Ground Truth 进行分析和优化。
    """

    def __init__(self, confidence_threshold: float = 0.85):
        """
        Args:
            confidence_threshold: 置信度阈值
                当预处理 Agent 的置信度高于此值但识别率仍低时，
                认为已"尽力"，需要 Ground Truth 调优。
        """
        self.confidence_threshold = confidence_threshold
        self.optimization_history: List[Dict[str, Any]] = []

    def has_done_best_effort(
        self,
        preprocessing_result: Dict[str, Any],
        target_quality: float = 0.90,
    ) -> bool:
        """
        判断预处理 Agent 是否已尽力

        条件：
        1. Agent 报告的置信度高（认为自己做得不错）
        2. 但实际质量/识别率低于目标

        Args:
            preprocessing_result: 预处理结果
            target_quality: 目标质量

        Returns:
            是否已尽力但效果不佳
        """
        confidence = preprocessing_result.get("confidence", 0)
        coverage = preprocessing_result.get("coverage", 0)
        quality = preprocessing_result.get("quality_score", 0)

        # 高置信度 + 低质量 = 已尽力但效果不佳
        done_best = (
            confidence >= self.confidence_threshold and
            quality < target_quality
        )

        if done_best:
            logger.info(
                f"预处理 Agent 已尽力: 置信度 {confidence:.0%} "
                f"但质量 {quality:.0%} < 目标 {target_quality:.0%}"
            )

        return done_best

    def analyze_with_ground_truth(
        self,
        preprocessing_result: Dict[str, Any],
        ground_truth: Dict[str, Any],
        step_file: Path,
    ) -> ComparisonReport:
        """
        使用 Ground Truth 分析预处理结果

        Args:
            preprocessing_result: 预处理 Agent 的识别结果
            ground_truth: 真实情况
            step_file: STEP 文件路径

        Returns:
            对比报告
        """
        print("\n" + "=" * 70)
        print("🔬 Ground Truth 分析模式")
        print("=" * 70)

        report = ComparisonReport(
            preprocessing_components=preprocessing_result.get("component_count", 0),
            preprocessing_confidence=preprocessing_result.get("confidence", 0),
            preprocessing_coverage=preprocessing_result.get("coverage", 0),
            ground_truth_components=len(ground_truth.get("components", [])),
            ground_truth_defects=ground_truth.get("defects", {}),
            ground_truth_quality=ground_truth.get("quality_score", 1.0),
        )

        # 分析差异
        self._analyze_differences(report, preprocessing_result, ground_truth)

        # 生成优化建议
        self._generate_suggestions(report, step_file)

        # 打印报告
        self._print_comparison_report(report)

        return report

    def _analyze_differences(
        self,
        report: ComparisonReport,
        preprocessing_result: Dict[str, Any],
        ground_truth: Dict[str, Any],
    ):
        """分析预处理结果与 Ground Truth 的差异"""

        print("\n📊 差异分析:")

        # 组件数量差异
        component_diff = report.ground_truth_components - report.preprocessing_components
        if component_diff > 0:
            print(f"   ⚠️  漏检组件: 约 {component_diff} 个")
            report.missing_components = [f"missing_{i}" for i in range(component_diff)]
        elif component_diff < 0:
            print(f"   ⚠️  过度分割: 约 {-component_diff} 个")
            report.extra_components = [f"extra_{i}" for i in range(-component_diff)]
        else:
            print(f"   ✅ 组件数量匹配")

        # 质量差异
        quality_gap = report.ground_truth_quality - report.preprocessing_confidence
        if quality_gap > 0.1:
            print(f"   ⚠️  质量评估偏差: {quality_gap:.0%}")
            report.misclassified.append("quality_mismatch")

        # 缺陷影响分析
        total_defects = sum(report.ground_truth_defects.values())
        if total_defects > 50:
            print(f"   ⚠️  高缺陷环境 ({total_defects} 个缺陷) 可能影响识别")

    def _generate_suggestions(
        self,
        report: ComparisonReport,
        step_file: Path,
    ):
        """生成优化建议"""

        print("\n💡 优化建议:")

        suggestions = []

        # 建议 1: 合并阈值调整
        if report.extra_components or report.preprocessing_components > report.ground_truth_components + 2:
            suggestions.append(OptimizationSuggestion(
                category=OptimizationCategory.MERGE_THRESHOLD,
                title="降低组件合并阈值",
                description="当前过度分割，应更积极地合并相似组件",
                current_value="0.85",
                suggested_value="0.75",
                expected_improvement=0.15,
                priority=8,
            ))

        # 建议 2: 分割优化
        if report.missing_components:
            suggestions.append(OptimizationSuggestion(
                category=OptimizationCategory.SEGMENTATION,
                title="增强边界分割算法",
                description="存在漏检，需要更敏感的边界检测",
                current_value="标准算法",
                suggested_value="自适应阈值",
                expected_improvement=0.20,
                priority=9,
            ))

        # 建议 3: 缺陷处理
        if report.ground_truth_defects.get("micro_faces", 0) > 100:
            suggestions.append(OptimizationSuggestion(
                category=OptimizationCategory.POST_PROCESSING,
                title="微小面合并预处理",
                description=f"检测到 {report.ground_truth_defects['micro_faces']} 个微小面",
                current_value="无处理",
                suggested_value="合并 < 1mm 面",
                expected_improvement=0.12,
                priority=7,
            ))

        # 建议 4: 特征检测增强
        if report.preprocessing_confidence < 0.8:
            suggestions.append(OptimizationSuggestion(
                category=OptimizationCategory.FEATURE_DETECTION,
                title="特征检测灵敏度提升",
                description="低置信度表明特征检测不足",
                current_value="标准灵敏度",
                suggested_value="高灵敏度 + 二次验证",
                expected_improvement=0.18,
                priority=6,
            ))

        # 建议 5: 模型训练
        if len(suggestions) >= 3:
            suggestions.append(OptimizationSuggestion(
                category=OptimizationCategory.TRAINING,
                title="收集训练数据重新训练",
                description="多项指标不佳，建议使用当前数据集微调模型",
                current_value="基础模型",
                suggested_value="微调模型",
                expected_improvement=0.25,
                priority=10,
            ))

        # 按优先级排序
        suggestions.sort(key=lambda x: x.priority, reverse=True)

        for i, suggestion in enumerate(suggestions, 1):
            print(f"   {i}. {suggestion}")
            print(f"      优先级: {'⭐' * (suggestion.priority // 2)}")

        report.suggestions = suggestions

    def _print_comparison_report(self, report: ComparisonReport):
        """打印对比报告"""

        print("\n" + "-" * 70)
        print("📋 对比分析报告")
        print("-" * 70)

        print("\n预处理 Agent 结果:")
        print(f"  组件数: {report.preprocessing_components}")
        print(f"  置信度: {report.preprocessing_confidence:.0%}")
        print(f"  覆盖率: {report.preprocessing_coverage:.0%}")

        print("\nGround Truth:")
        print(f"  实际组件: {report.ground_truth_components}")
        print(f"  质量分数: {report.ground_truth_quality:.0%}")

        print("\n缺陷情况:")
        for defect_type, count in report.ground_truth_defects.items():
            if count > 0:
                print(f"  {defect_type}: {count}")

        print(f"\n优化建议: {len(report.suggestions)} 条")
        print("-" * 70)

    def apply_optimizations(
        self,
        suggestions: List[OptimizationSuggestion],
    ) -> Dict[str, Any]:
        """
        应用优化建议

        返回优化后的配置参数
        """
        config = {
            "merge_threshold": 0.85,
            "segmentation_algorithm": "standard",
            "feature_sensitivity": "normal",
            "preprocess_micro_faces": False,
        }

        print("\n🔧 应用优化配置:")

        for suggestion in suggestions:
            if suggestion.category == OptimizationCategory.MERGE_THRESHOLD:
                try:
                    config["merge_threshold"] = float(suggestion.suggested_value)
                    print(f"  ✅ merge_threshold = {config['merge_threshold']}")
                except ValueError:
                    pass

            elif suggestion.category == OptimizationCategory.SEGMENTATION:
                config["segmentation_algorithm"] = suggestion.suggested_value
                print(f"  ✅ segmentation_algorithm = {config['segmentation_algorithm']}")

            elif suggestion.category == OptimizationCategory.POST_PROCESSING:
                if "微小面" in suggestion.title:
                    config["preprocess_micro_faces"] = True
                    print(f"  ✅ preprocess_micro_faces = True")

            elif suggestion.category == OptimizationCategory.FEATURE_DETECTION:
                config["feature_sensitivity"] = "high"
                print(f"  ✅ feature_sensitivity = high")

        # 保存到历史
        self.optimization_history.append({
            "config": config.copy(),
            "suggestions_count": len(suggestions),
            "timestamp": __import__("datetime").datetime.now().isoformat(),
        })

        return config

    def get_optimization_summary(self) -> str:
        """获取优化历史摘要"""
        if not self.optimization_history:
            return "无优化记录"

        latest = self.optimization_history[-1]
        return (
            f"最新优化 ({latest['timestamp']}): "
            f"{latest['suggestions_count']} 条建议已应用"
        )
