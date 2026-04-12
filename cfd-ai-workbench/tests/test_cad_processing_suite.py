#!/usr/bin/env python3
"""
CAD 处理全面测试套件

使用多 Agent 优化框架测试多种 CAD 处理场景：
1. 不同缺陷类型
2. 不同飞机类型
3. 批量处理
4. 边界情况
5. 性能基准
"""

import sys
import time
from pathlib import Path
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from enum import Enum

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.multi_agent.task_coordinator import TaskCoordinator, Task, TaskPriority, TaskResult
from services.multi_agent.teams import GeometryGeneratorTeam, CADRecognizerTeam
from services.multi_agent.preprocessing_optimizer import (
    PreprocessingOptimizer,
    OptimizationCategory,
    ComparisonReport,
)
from services.geometry_generator import (
    GeometryGenerator,
    GeometrySpec,
    AircraftType,
    DefectConfig,
    DefectType,
)


class TestScenario(Enum):
    """测试场景类型"""
    LOW_DEFECTS = "low_defects"           # 低缺陷
    HIGH_DEFECTS = "high_defects"         # 高缺陷
    MICRO_FACES = "micro_faces"           # 微小面问题
    SHARP_EDGES = "sharp_edges"           # 尖锐边问题
    GAPS = "gaps"                         # 缝隙问题
    COMPLEX_DEFECTS = "complex_defects"   # 复合缺陷
    CLEAN_GEOMETRY = "clean_geometry"     # 干净几何


@dataclass
class TestResult:
    """单个测试结果"""
    scenario: TestScenario
    aircraft_type: AircraftType
    defect_types: List[DefectType]

    # 几何生成
    step_file: Optional[Path] = None
    file_size_kb: float = 0
    generation_time: float = 0

    # Ground Truth
    ground_truth: Dict[str, Any] = field(default_factory=dict)

    # 预处理结果
    component_count: int = 0
    confidence: float = 0
    coverage: float = 0
    quality_score: float = 0
    processing_time: float = 0

    # 优化结果
    optimization_applied: bool = False
    iterations: int = 0
    final_confidence: float = 0
    improvement: float = 0

    def get_summary(self) -> str:
        """获取摘要"""
        status = "✅" if self.quality_score >= 0.8 else "⚠️" if self.quality_score >= 0.6 else "❌"
        return (
            f"{status} {self.scenario.value} | "
            f"{self.aircraft_type.value}: "
            f"{self.component_count} 组件, "
            f"质量 {self.quality_score:.0%}"
        )


class CADProcessingTestSuite:
    """CAD 处理测试套件"""

    def __init__(self):
        self.coordinator = TaskCoordinator("CAD-TEST-SUITE")
        self.optimizer = PreprocessingOptimizer(confidence_threshold=0.70)

        # 注册团队
        self.coordinator.register_team(GeometryGeneratorTeam("GEO-GEN"))
        self.coordinator.register_team(CADRecognizerTeam("CAD-REC"))

        # 测试结果
        self.results: List[TestResult] = []

    def get_test_scenarios(self) -> List[Dict[str, Any]]:
        """获取所有测试场景"""
        scenarios = []

        # 场景 1: 干净几何（基线）
        scenarios.append({
            "name": TestScenario.CLEAN_GEOMETRY,
            "aircraft_type": AircraftType.NARROW_BODY,
            "defects": [],
            "severity": 0.0,
        })

        # 场景 2: 低缺陷
        scenarios.append({
            "name": TestScenario.LOW_DEFECTS,
            "aircraft_type": AircraftType.NARROW_BODY,
            "defects": [DefectType.MICRO_FACES],
            "severity": 0.3,
        })

        # 场景 3: 高缺陷
        scenarios.append({
            "name": TestScenario.HIGH_DEFECTS,
            "aircraft_type": AircraftType.NARROW_BODY,
            "defects": [
                DefectType.MICRO_FACES,
                DefectType.SHARP_EDGES,
                DefectType.TOLERANCE_GAPS,
            ],
            "severity": 0.8,
        })

        # 场景 4: 微小面主导
        scenarios.append({
            "name": TestScenario.MICRO_FACES,
            "aircraft_type": AircraftType.WIDE_BODY,
            "defects": [DefectType.MICRO_FACES, DefectType.DEGENERATE_FACES],
            "severity": 0.9,
        })

        # 场景 5: 尖锐边主导
        scenarios.append({
            "name": TestScenario.SHARP_EDGES,
            "aircraft_type": AircraftType.REGIONAL,
            "defects": [DefectType.SHARP_EDGES, DefectType.NON_MANIFOLD_EDGES],
            "severity": 0.7,
        })

        # 场景 6: 复合缺陷
        scenarios.append({
            "name": TestScenario.COMPLEX_DEFECTS,
            "aircraft_type": AircraftType.BUSINESS,
            "defects": [
                DefectType.MICRO_FACES,
                DefectType.SHARP_EDGES,
                DefectType.TOLERANCE_GAPS,
                DefectType.DUPLICATE_FACES,
            ],
            "severity": 0.85,
        })

        # 场景 7: 宽体客机（复杂几何）
        scenarios.append({
            "name": TestScenario.LOW_DEFECTS,
            "aircraft_type": AircraftType.WIDE_BODY,
            "defects": [DefectType.MICRO_FACES],
            "severity": 0.4,
        })

        return scenarios

    def generate_test_geometry(
        self,
        aircraft_type: AircraftType,
        defect_types: List[DefectType],
        severity: float,
    ) -> tuple[Path, Dict[str, Any], float]:
        """生成测试几何"""
        spec = GeometrySpec(aircraft_type=aircraft_type)

        defect_config = DefectConfig(
            defect_types=defect_types,
            severity=severity,
            random_seed=42,
        )

        start = time.time()
        generator = GeometryGenerator(seed=42)
        aircraft = generator.generate_aircraft(spec, defect_config)
        generation_time = time.time() - start

        # 导出
        output_dir = Path("test geometries/suite_test")
        output_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{aircraft_type.value}_{'_'.join(d.value for d in defect_types) if defect_types else 'clean'}.step"
        step_file = output_dir / filename

        generator.export_step(aircraft, step_file)

        quality_report = generator.get_quality_report()

        ground_truth = {
            "aircraft_type": aircraft_type.value,
            "defects": {
                "sharp_edges": quality_report.sharp_edges,
                "micro_faces": quality_report.micro_faces,
                "non_manifold_edges": quality_report.non_manifold_edges,
                "degenerate_faces": quality_report.degenerate_faces,
            },
            "quality_score": quality_report.quality_score,
            "total_defects": (
                quality_report.sharp_edges +
                quality_report.micro_faces +
                quality_report.non_manifold_edges +
                quality_report.degenerate_faces
            ),
        }

        return step_file, ground_truth, generation_time

    def run_single_test(
        self,
        scenario: TestScenario,
        aircraft_type: AircraftType,
        defect_types: List[DefectType],
        severity: float,
        enable_optimization: bool = True,
    ) -> TestResult:
        """运行单个测试"""
        result = TestResult(
            scenario=scenario,
            aircraft_type=aircraft_type,
            defect_types=defect_types,
        )

        # 生成几何
        step_file, ground_truth, gen_time = self.generate_test_geometry(
            aircraft_type, defect_types, severity
        )
        result.step_file = step_file
        result.ground_truth = ground_truth
        result.generation_time = gen_time
        result.file_size_kb = step_file.stat().st_size / 1024

        # 运行预处理（带优化）
        config = {}
        iterations = 0

        for iteration in range(3):  # 最多 3 次迭代
            iterations += 1

            # 创建任务
            task = self.coordinator.create_task(
                task_type="recognize_cad",
                description=f"识别 {scenario.value}",
                input_data={"step_file": str(step_file), **config},
                priority=TaskPriority.HIGH,
            )

            # 执行
            start = time.time()
            self.coordinator.assign_task(task.task_id)
            task_result = self.coordinator.execute_task(task.task_id)
            processing_time = time.time() - start

            # 更新结果
            result.component_count = task_result.output_data.get("component_count", 0)
            result.confidence = task_result.output_data.get("confidence", 0)
            result.coverage = task_result.output_data.get("coverage", 0)
            result.quality_score = task_result.quality_score
            result.processing_time = processing_time

            # 检查是否需要优化
            if not enable_optimization:
                break

            preprocessing_result = {
                "component_count": result.component_count,
                "confidence": result.confidence,
                "coverage": result.coverage,
                "quality_score": result.quality_score,
            }

            has_done_best = self.optimizer.has_done_best_effort(
                preprocessing_result,
                target_quality=0.85,
            )

            if not has_done_best:
                # 质量已经足够好，停止
                break

            # 应用优化
            if iteration < 2:  # 最多优化 2 次
                report = self.optimizer.analyze_with_ground_truth(
                    preprocessing_result,
                    ground_truth,
                    step_file,
                )

                if report.suggestions:
                    config = self.optimizer.apply_optimizations(report.suggestions)
                    result.optimization_applied = True
                else:
                    break
            else:
                break

        result.iterations = iterations
        result.final_confidence = result.confidence

        # 计算改进（假设初始是 60%）
        result.improvement = result.final_confidence - 0.6

        return result

    def run_all_tests(self, enable_optimization: bool = True):
        """运行所有测试"""
        print("\n" + "=" * 80)
        print("🧪 CAD 处理全面测试套件")
        print("=" * 80)

        scenarios = self.get_test_scenarios()

        print(f"\n测试场景: {len(scenarios)}")
        print(f"优化模式: {'启用' if enable_optimization else '禁用'}")

        results = []

        for i, scenario_def in enumerate(scenarios, 1):
            print(f"\n{'─' * 80}")
            print(f"测试 {i}/{len(scenarios)}: {scenario_def['name'].value}")
            print(f"  飞机类型: {scenario_def['aircraft_type'].value}")
            print(f"  缺陷: {[d.value for d in scenario_def['defects']]}")
            print(f"  严重程度: {scenario_def['severity']}")
            print(f"  {'─' * 80}")

            result = self.run_single_test(
                scenario=scenario_def['name'],
                aircraft_type=scenario_def['aircraft_type'],
                defect_types=scenario_def['defects'],
                severity=scenario_def['severity'],
                enable_optimization=enable_optimization,
            )

            results.append(result)

            # 打印结果
            print(f"\n结果:")
            print(f"  组件数: {result.component_count}")
            print(f"  置信度: {result.confidence:.0%}")
            print(f"  覆盖率: {result.coverage:.0%}")
            print(f"  质量分数: {result.quality_score:.0%}")
            print(f"  处理时间: {result.processing_time:.2f}s")
            if result.optimization_applied:
                print(f"  迭代次数: {result.iterations}")
                print(f"  质量改进: {result.improvement:+.1%}")

        self.results = results

        # 打印总结报告
        self._print_summary_report()

        return results

    def _print_summary_report(self):
        """打印总结报告"""
        print("\n" + "=" * 80)
        print("📊 测试总结报告")
        print("=" * 80)

        # 按质量分组
        excellent = [r for r in self.results if r.quality_score >= 0.85]
        good = [r for r in self.results if 0.7 <= r.quality_score < 0.85]
        fair = [r for r in self.results if 0.5 <= r.quality_score < 0.7]
        poor = [r for r in self.results if r.quality_score < 0.5]

        print(f"\n质量分布:")
        print(f"  优秀 (≥85%): {len(excellent)}")
        print(f"  良好 (70-85%): {len(good)}")
        print(f"  一般 (50-70%): {len(fair)}")
        print(f"  较差 (<50%): {len(poor)}")

        # 场景性能
        print(f"\n场景性能:")
        for result in self.results:
            print(f"  {result.get_summary()}")

        # 统计
        avg_quality = sum(r.quality_score for r in self.results) / len(self.results)
        avg_confidence = sum(r.confidence for r in self.results) / len(self.results)
        avg_components = sum(r.component_count for r in self.results) / len(self.results)
        avg_time = sum(r.processing_time for r in self.results) / len(self.results)

        optimized_count = sum(1 for r in self.results if r.optimization_applied)

        print(f"\n整体统计:")
        print(f"  平均质量: {avg_quality:.0%}")
        print(f"  平均置信度: {avg_confidence:.0%}")
        print(f"  平均组件数: {avg_components:.1f}")
        print(f"  平均处理时间: {avg_time:.2f}s")
        print(f"  优化应用: {optimized_count}/{len(self.results)}")

        # 推荐改进
        if poor:
            print(f"\n⚠️  需要改进的场景:")
            for r in poor:
                print(f"  - {r.scenario.value}: {r.quality_score:.0%}")


def main():
    """主入口"""
    suite = CADProcessingTestSuite()
    suite.run_all_tests(enable_optimization=True)
    return 0


if __name__ == "__main__":
    exit(main())
