#!/usr/bin/env python3
"""
预处理 Agent 优化测试

当预处理 Agent 已尽力但效果不佳时，使用 Ground Truth 进行调优。
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.multi_agent.task_coordinator import TaskCoordinator, Task, TaskPriority, TaskResult
from services.multi_agent.teams import GeometryGeneratorTeam, CADRecognizerTeam
from services.multi_agent.preprocessing_optimizer import (
    PreprocessingOptimizer,
    OptimizationCategory,
)
from services.geometry_generator import (
    GeometryGenerator,
    GeometrySpec,
    AircraftType,
    DefectConfig,
    DefectType,
)


class PreprocessingOptimizationTest:
    """预处理优化测试"""

    def __init__(self):
        self.coordinator = TaskCoordinator("OPTIMIZATION-TEST")
        # 降低阈值以触发优化（演示用）
        self.optimizer = PreprocessingOptimizer(confidence_threshold=0.50)

        # 注册团队
        self.coordinator.register_team(GeometryGeneratorTeam("GEO-GEN"))
        self.coordinator.register_team(CADRecognizerTeam("CAD-REC"))

    def generate_challenging_geometry(self) -> tuple[Path, dict]:
        """生成具有挑战性的几何（高缺陷）"""
        print("\n" + "=" * 70)
        print("🔧 生成高缺陷测试几何")
        print("=" * 70)

        spec = GeometrySpec(
            aircraft_type=AircraftType.NARROW_BODY,
            fuselage_length=12.0,
            wing_span=15.0,
        )

        # 高缺陷配置
        defect_config = DefectConfig(
            defect_types=[
                DefectType.MICRO_FACES,
                DefectType.TOLERANCE_GAPS,
                DefectType.SHARP_EDGES,
                DefectType.DUPLICATE_FACES,
            ],
            severity=0.9,  # 高严重程度
            random_seed=42,
        )

        generator = GeometryGenerator(seed=42)
        aircraft = generator.generate_aircraft(spec, defect_config)

        output_dir = Path("test geometries/optimization_test")
        output_dir.mkdir(parents=True, exist_ok=True)
        step_file = output_dir / "challenging_aircraft.step"

        generator.export_step(aircraft, step_file)
        quality_report = generator.get_quality_report()

        ground_truth = {
            "components": ["fuselage", "wing", "tail", "engine", "control_surfaces"],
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

        print(f"\n✅ 生成完成: {step_file.name}")
        print(f"   文件大小: {step_file.stat().st_size / 1024:.1f} KB")
        print(f"\n📊 Ground Truth:")
        print(f"   质量分数: {ground_truth['quality_score']:.0%}")
        print(f"   总缺陷数: {ground_truth['total_defects']}")
        print(f"   - 微小面: {ground_truth['defects']['micro_faces']}")
        print(f"   - 尖锐边: {ground_truth['defects']['sharp_edges']}")

        return step_file, ground_truth

    def run_preprocessing_test(
        self,
        step_file: Path,
        config: dict = None,
    ) -> TaskResult:
        """运行预处理测试"""
        print("\n" + "=" * 70)
        print("🔍 预处理 Agent 测试")
        print("=" * 70)

        # 创建任务
        task = self.coordinator.create_task(
            task_type="recognize_cad",
            description="识别高缺陷飞机组件",
            input_data={"step_file": str(step_file)},
            priority=TaskPriority.HIGH,
        )

        # 如果有优化配置，应用到输入
        if config:
            task.input_data.update(config)
            print(f"\n🔧 使用优化配置:")
            for key, value in config.items():
                print(f"   {key} = {value}")

        # 执行
        self.coordinator.assign_task(task.task_id)
        result = self.coordinator.execute_task(task.task_id)

        print(f"\n📋 预处理结果:")
        print(f"   组件数: {result.output_data.get('component_count', 0)}")
        print(f"   置信度: {result.output_data.get('confidence', 0):.0%}")
        print(f"   覆盖率: {result.output_data.get('coverage', 0):.0%}")
        print(f"   质量分数: {result.quality_score:.0%}")

        return result

    def check_and_optimize(
        self,
        result: TaskResult,
        ground_truth: dict,
        step_file: Path,
    ) -> tuple[bool, dict]:
        """检查是否需要优化，如果需要则进行优化"""
        print("\n" + "=" * 70)
        print("🔬 优化评估")
        print("=" * 70)

        # 构建预处理结果字典
        preprocessing_result = {
            "component_count": result.output_data.get("component_count", 0),
            "confidence": result.output_data.get("confidence", 0),
            "coverage": result.output_data.get("coverage", 0),
            "quality_score": result.quality_score,
        }

        # 检查是否已尽力
        has_done_best = self.optimizer.has_done_best_effort(
            preprocessing_result,
            target_quality=0.85,
        )

        if not has_done_best:
            print("\n✅ 预处理 Agent 表现良好，无需优化")
            return False, {}

        print("\n⚠️  检测到: Agent 已尽力但效果不佳")
        print("   → 启用 Ground Truth 分析模式\n")

        # 进行 Ground Truth 分析
        report = self.optimizer.analyze_with_ground_truth(
            preprocessing_result,
            ground_truth,
            step_file,
        )

        # 应用优化
        if report.suggestions:
            print("\n" + "=" * 70)
            print("🔧 应用优化配置")
            print("=" * 70)

            optimized_config = self.optimizer.apply_optimizations(report.suggestions)

            return True, optimized_config

        return False, {}

    def run_optimization_cycle(self, max_iterations: int = 3):
        """运行优化循环"""
        print("\n" + "=" * 70)
        print("🚀 预处理 Agent 优化循环")
        print("=" * 70)

        # 生成测试几何
        step_file, ground_truth = self.generate_challenging_geometry()

        current_config = {}
        results = []

        for iteration in range(1, max_iterations + 1):
            print(f"\n{'=' * 70}")
            print(f"📍 迭代 {iteration}/{max_iterations}")
            print('=' * 70)

            # 运行预处理
            result = self.run_preprocessing_test(step_file, current_config)
            results.append(result)

            # 检查是否需要优化
            needs_optimization, optimized_config = self.check_and_optimize(
                result, ground_truth, step_file
            )

            if not needs_optimization:
                print(f"\n✅ 优化完成！无需进一步调整")
                break

            if iteration < max_iterations:
                current_config = optimized_config
                print(f"\n→ 应用优化配置进入下一轮迭代")
            else:
                print(f"\n⚠️  达到最大迭代次数")

        # 最终报告
        self._print_final_report(results, ground_truth)

        return results

    def _print_final_report(self, results: list, ground_truth: dict):
        """打印最终报告"""
        print("\n" + "=" * 70)
        print("📊 优化总结报告")
        print("=" * 70)

        print(f"\n迭代历史:")
        for i, result in enumerate(results, 1):
            conf = result.output_data.get("confidence", 0)
            qual = result.quality_score
            print(f"  迭代 {i}: 置信度 {conf:.0%} | 质量 {qual:.0%}")

        # 计算改进
        if len(results) >= 2:
            first_quality = results[0].quality_score
            last_quality = results[-1].quality_score
            improvement = (last_quality - first_quality) / first_quality * 100

            print(f"\n质量改进:")
            print(f"  初始: {first_quality:.0%}")
            print(f"  最终: {last_quality:.0%}")
            print(f"  提升: {improvement:+.1f}%")

        print(f"\nGround Truth 参考:")
        print(f"  质量分数: {ground_truth['quality_score']:.0%}")
        print(f"  总缺陷数: {ground_truth['total_defects']}")

        print(f"\n优化历史:")
        print(f"  {self.optimizer.get_optimization_summary()}")


def main():
    """主入口"""
    test = PreprocessingOptimizationTest()
    test.run_optimization_cycle(max_iterations=3)
    return 0


if __name__ == "__main__":
    exit(main())
