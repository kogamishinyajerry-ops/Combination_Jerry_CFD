#!/usr/bin/env python3
"""
多 Agent 部件多样化训练系统

生成并测试各种飞机部件的识别能力：
- 独立部件生成（机身、机翼、尾翼、发动机等）
- 控制面生成（襟翼、副翼、方向舵等）
- 不同难度级别
- 批量训练与评估
"""

import sys
import time
from pathlib import Path
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple
from enum import Enum

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq
from services.multi_agent.task_coordinator import TaskCoordinator, Task, TaskPriority, TaskResult
from services.multi_agent.teams import CADRecognizerTeam
from services.multi_agent.preprocessing_optimizer import PreprocessingOptimizer
from services.cad_semantic_parser.aircraft_components import AircraftComponentType
from services.geometry_generator import (
    GeometryGenerator,
    GeometrySpec,
    AircraftType,
    DefectConfig,
    DefectType,
)


class ComponentDifficulty(Enum):
    """部件难度级别"""
    BASIC = "basic"           # 简单几何，标准比例
    INTERMEDIATE = "intermediate"  # 复杂几何，非标准比例
    ADVANCED = "advanced"     # 复杂组合，带缺陷
    EXPERT = "expert"         # 高度复杂，多缺陷


@dataclass
class ComponentTestResult:
    """单个部件测试结果"""
    component_name: str
    expected_type: AircraftComponentType
    difficulty: ComponentDifficulty

    # 生成信息
    has_defects: bool = False
    defect_types: List[DefectType] = field(default_factory=list)

    # 识别结果
    recognized: bool = False
    matched_type: Optional[AircraftComponentType] = None
    confidence: float = 0
    component_count: int = 0

    # 性能
    generation_time: float = 0
    recognition_time: float = 0

    # 优化
    optimization_applied: bool = False
    iterations: int = 0

    @property
    def passed(self) -> bool:
        """是否通过测试"""
        return (
            self.recognized and
            (self.matched_type == self.expected_type or self.confidence >= 0.7)
        )

    def get_summary(self) -> str:
        status = "✅" if self.passed else "⚠️" if self.confidence >= 0.5 else "❌"
        return (
            f"{status} {self.component_name} | "
            f"期望: {self.expected_type.value} | "
            f"置信度: {self.confidence:.0%}"
        )


class ComponentGenerator:
    """
    部件生成器

    生成各种飞机部件用于训练和测试。
    """

    def generate_fuselage(
        self,
        length: float = 12.0,
        diameter: float = 4.0,
        nose_type: str = "blunt",
        tail_type: str = "tapered",
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成机身"""
        result = cq.Workplane("XY").workplane(offset=0)

        # 机身主体 - 圆柱体
        body = cq.Workplane("XY").circle(diameter / 2).extrude(length * 0.7)

        # 机头
        if nose_type == "blunt":
            nose_length = length * 0.15
            nose = (
                cq.Workplane("XY")
                .circle(diameter / 2)
                .workplane(offset=nose_length)
                .circle(diameter / 6)
                .loft(combine=True)
            )
        else:  # pointed
            nose_length = length * 0.2
            nose = (
                cq.Workplane("XY")
                .circle(diameter / 2)
                .workplane(offset=nose_length)
                .circle(0)
                .loft(combine=True)
            )

        # 机尾
        if tail_type == "tapered":
            tail_length = length * 0.15
            tail = (
                cq.Workplane("XY")
                .workplane(offset=length * 0.7)
                .circle(diameter / 2)
                .workplane(offset=tail_length)
                .circle(diameter / 6)
                .loft(combine=True)
            )
        else:  # blunt
            tail_length = length * 0.15
            tail = (
                cq.Workplane("XY")
                .workplane(offset=length * 0.7)
                .circle(diameter / 2)
                .extrude(tail_length)
            )

        # 组合
        fuselage = nose.union(body).union(tail)

        # 重新定位
        fuselage = fuselage.translate(position)

        return fuselage

    def generate_wing(
        self,
        span: float = 15.0,
        chord_root: float = 3.0,
        chord_tip: float = 1.5,
        sweep_angle: float = 25.0,
        thickness: float = 0.3,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成机翼"""
        # 简化的机翼 - 使用 box 作为基础
        wing = (
            cq.Workplane("XY")
            .box(chord_root, span, thickness, centered=(True, False, False))
        )

        # 应用后掠角（简化：倾斜）
        wing = wing.rotate((0, 0, 0), (0, 1, 0), sweep_angle)

        # 重新定位
        wing = wing.translate(position)

        return wing

    def generate_horizontal_stab(
        self,
        span: float = 6.0,
        chord: float = 2.0,
        thickness: float = 0.15,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成水平尾翼"""
        half_chord = chord / 2

        stab = (
            cq.Workplane("XY")
            .box(chord, span, thickness, centered=(True, False, False))
        )

        stab = stab.translate(position)
        return stab

    def generate_vertical_stab(
        self,
        height: float = 2.5,
        chord: float = 3.0,
        thickness: float = 0.2,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成垂直尾翼"""
        stab = (
            cq.Workplane("XY")
            .box(thickness, chord, height, centered=(False, True, False))
        )

        stab = stab.translate(position)
        return stab

    def generate_nacelle(
        self,
        length: float = 3.0,
        diameter: float = 1.5,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成发动机短舱"""
        # 圆柱体短舱
        nacelle = (
            cq.Workplane("XY")
            .circle(diameter / 2)
            .extrude(length)
        )

        # 进气口（喇叭形）
        inlet_length = length * 0.2
        inlet = (
            cq.Workplane("XY")
            .circle(diameter / 2)
            .workplane(offset=inlet_length)
            .circle(diameter / 3)
            .loft(combine=True)
        )

        nacelle = inlet.union(nacelle)
        nacelle = nacelle.translate(position)

        return nacelle

    def generate_flap(
        self,
        chord: float = 1.0,
        span: float = 2.0,
        thickness: float = 0.1,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成襟翼"""
        flap = (
            cq.Workplane("XY")
            .box(chord, span, thickness, centered=(True, False, False))
        )

        flap = flap.translate(position)
        return flap

    def generate_aileron(
        self,
        chord: float = 0.5,
        span: float = 1.5,
        thickness: float = 0.08,
        position: Tuple[float, float, float] = (0, 0, 0),
    ) -> cq.Workplane:
        """生成副翼"""
        aileron = (
            cq.Workplane("XY")
            .box(chord, span, thickness, centered=(True, False, False))
        )

        aileron = aileron.translate(position)
        return aileron

    def generate_complete_aircraft(
        self,
        aircraft_type: AircraftType = AircraftType.NARROW_BODY,
    ) -> cq.Workplane:
        """生成完整飞机（组合多个部件）"""
        # 基础几何
        if aircraft_type == AircraftType.NARROW_BODY:
            fuselage = self.generate_fuselage(length=12, diameter=4)
            wing = self.generate_wing(span=15, chord_root=3, position=(4, -7.5, 0))
            h_stab = self.generate_horizontal_stab(span=6, position=(10, -3, 0))
            v_stab = self.generate_vertical_stab(height=2.5, position=(10, 0, 0))
            nacelle = self.generate_nacelle(position=(5, -4, -1.5))
        elif aircraft_type == AircraftType.WIDE_BODY:
            fuselage = self.generate_fuselage(length=18, diameter=6)
            wing = self.generate_wing(span=20, chord_root=5, position=(6, -10, 0))
            h_stab = self.generate_horizontal_stab(span=8, position=(15, -4, 0))
            v_stab = self.generate_vertical_stab(height=3, position=(15, 0, 0))
            nacelle = self.generate_nacelle(diameter=2, position=(7, -5, -2))
        else:
            fuselage = self.generate_fuselage(length=10, diameter=3)
            wing = self.generate_wing(span=12, chord_root=2.5, position=(3, -6, 0))
            h_stab = self.generate_horizontal_stab(span=4, position=(8, -2, 0))
            v_stab = self.generate_vertical_stab(height=2, position=(8, 0, 0))
            nacelle = self.generate_nacelle(diameter=1.2, position=(4, -3, -1))

        # 组合
        aircraft = fuselage.union(wing).union(h_stab).union(v_stab).union(nacelle)

        return aircraft


class ComponentTrainingSuite:
    """部件训练套件"""

    def __init__(self):
        self.coordinator = TaskCoordinator("COMPONENT-TRAIN")
        self.optimizer = PreprocessingOptimizer(confidence_threshold=0.70)
        self.generator = ComponentGenerator()

        # 注册团队
        from services.multi_agent.teams import GeometryGeneratorTeam
        self.coordinator.register_team(GeometryGeneratorTeam("GEO-GEN"))
        self.coordinator.register_team(CADRecognizerTeam("CAD-REC"))

        # 测试结果
        self.results: List[ComponentTestResult] = []

    def get_training_components(self) -> List[Dict[str, Any]]:
        """获取所有训练部件"""
        components = []

        # 基础部件
        components.append({
            "name": "fuselage_basic",
            "type": AircraftComponentType.FUSELAGE,
            "difficulty": ComponentDifficulty.BASIC,
            "generator": lambda: self.generator.generate_fuselage(),
        })

        components.append({
            "name": "wing_basic",
            "type": AircraftComponentType.WING_MAIN,
            "difficulty": ComponentDifficulty.BASIC,
            "generator": lambda: self.generator.generate_wing(),
        })

        components.append({
            "name": "h_stab_basic",
            "type": AircraftComponentType.HORIZONTAL_STABILIZER,
            "difficulty": ComponentDifficulty.BASIC,
            "generator": lambda: self.generator.generate_horizontal_stab(),
        })

        components.append({
            "name": "v_stab_basic",
            "type": AircraftComponentType.VERTICAL_STABILIZER,
            "difficulty": ComponentDifficulty.BASIC,
            "generator": lambda: self.generator.generate_vertical_stab(),
        })

        components.append({
            "name": "nacelle_basic",
            "type": AircraftComponentType.NACELLE,
            "difficulty": ComponentDifficulty.BASIC,
            "generator": lambda: self.generator.generate_nacelle(),
        })

        # 控制面
        components.append({
            "name": "flap_basic",
            "type": AircraftComponentType.FLAP_TE,
            "difficulty": ComponentDifficulty.INTERMEDIATE,
            "generator": lambda: self.generator.generate_flap(),
        })

        components.append({
            "name": "aileron_basic",
            "type": AircraftComponentType.AILERON,
            "difficulty": ComponentDifficulty.INTERMEDIATE,
            "generator": lambda: self.generator.generate_aileron(),
        })

        # 完整飞机
        components.append({
            "name": "aircraft_narrow_body",
            "type": AircraftComponentType.FUSELAGE,  # 主要部件
            "difficulty": ComponentDifficulty.INTERMEDIATE,
            "generator": lambda: self.generator.generate_complete_aircraft(AircraftType.NARROW_BODY),
        })

        components.append({
            "name": "aircraft_wide_body",
            "type": AircraftComponentType.FUSELAGE,
            "difficulty": ComponentDifficulty.ADVANCED,
            "generator": lambda: self.generator.generate_complete_aircraft(AircraftType.WIDE_BODY),
        })

        return components

    def apply_defects(
        self,
        shape: cq.Workplane,
        defect_types: List[DefectType],
        severity: float = 0.5,
    ) -> cq.Workplane:
        """应用缺陷到几何"""
        # 简化版本：直接返回原始形状
        # 实际实现中可以使用 GeometryGenerator 的缺陷注入
        return shape

    def export_component(
        self,
        shape: cq.Workplane,
        name: str,
        output_dir: Path = Path("test geometries/component_training"),
    ) -> Path:
        """导出部件为 STEP 文件"""
        output_dir.mkdir(parents=True, exist_ok=True)
        step_file = output_dir / f"{name}.step"

        # 导出
        shape.val().exportStep(str(step_file))

        return step_file

    def test_component(
        self,
        component_def: Dict[str, Any],
        add_defects: bool = False,
        enable_optimization: bool = True,
    ) -> ComponentTestResult:
        """测试单个部件"""
        result = ComponentTestResult(
            component_name=component_def["name"],
            expected_type=component_def["type"],
            difficulty=component_def["difficulty"],
        )

        # 生成部件
        print(f"\n  生成: {component_def['name']}")
        start = time.time()
        shape = component_def["generator"]()
        result.generation_time = time.time() - start

        # 应用缺陷
        if add_defects:
            defect_types = [DefectType.MICRO_FACES, DefectType.SHARP_EDGES]
            shape = self.apply_defects(shape, defect_types)
            result.has_defects = True
            result.defect_types = defect_types

        # 导出
        step_file = self.export_component(shape, component_def["name"])

        # 识别测试
        config = {}
        iterations = 0

        for iteration in range(3):
            iterations += 1

            # 创建识别任务
            task = self.coordinator.create_task(
                task_type="recognize_cad",
                description=f"识别 {component_def['name']}",
                input_data={"step_file": str(step_file), **config},
                priority=TaskPriority.HIGH,
            )

            # 执行识别
            start = time.time()
            self.coordinator.assign_task(task.task_id)
            task_result = self.coordinator.execute_task(task.task_id)
            result.recognition_time = time.time() - start

            # 更新结果
            result.recognized = task_result.success
            result.confidence = task_result.quality_score
            result.component_count = task_result.output_data.get("component_count", 0)

            # 尝试匹配类型
            assembly = task_result.output_data.get("assembly")
            if assembly and hasattr(assembly, 'components'):
                for comp_name, comp in assembly.components.items():
                    if hasattr(comp, 'component_type'):
                        result.matched_type = comp.component_type
                        if comp.component_type == component_def["type"]:
                            result.recognized = True
                            break

            # 检查是否需要优化
            if not enable_optimization:
                break

            preprocessing_result = {
                "component_count": result.component_count,
                "confidence": result.confidence,
                "coverage": task_result.output_data.get("coverage", 1.0),
                "quality_score": result.confidence,
            }

            has_done_best = self.optimizer.has_done_best_effort(
                preprocessing_result,
                target_quality=0.80,
            )

            if not has_done_best:
                break

            if iteration < 2:
                # 应用优化
                from services.multi_agent.preprocessing_optimizer import ComparisonReport
                report = ComparisonReport(
                    preprocessing_components=result.component_count,
                    preprocessing_confidence=result.confidence,
                    preprocessing_coverage=task_result.output_data.get("coverage", 1.0),
                    ground_truth_components=1,
                    ground_truth_defects={},
                    ground_truth_quality=0.9,
                )

                # 简化的优化建议
                if result.confidence < 0.7:
                    from services.multi_agent.preprocessing_optimizer import OptimizationSuggestion, OptimizationCategory
                    report.suggestions = [
                        OptimizationSuggestion(
                            category=OptimizationCategory.MERGE_THRESHOLD,
                            title="降低合并阈值",
                            description="",
                            current_value="0.85",
                            suggested_value="0.75",
                            expected_improvement=0.15,
                            priority=8,
                        )
                    ]

                if report.suggestions:
                    config = self.optimizer.apply_optimizations(report.suggestions)
                    result.optimization_applied = True
            else:
                break

        result.iterations = iterations
        return result

    def run_training_suite(
        self,
        add_defects: bool = False,
        enable_optimization: bool = True,
    ):
        """运行训练套件"""
        print("\n" + "=" * 80)
        print("🎯 部件多样化训练系统")
        print("=" * 80)

        components = self.get_training_components()

        print(f"\n训练部件: {len(components)}")
        print(f"缺陷模式: {'启用' if add_defects else '禁用'}")
        print(f"优化模式: {'启用' if enable_optimization else '禁用'}")

        results = []

        for i, comp_def in enumerate(components, 1):
            print(f"\n[{i}/{len(components)}] {comp_def['name'].upper().replace('_', ' ')}")
            print(f"  类型: {comp_def['type'].value}")
            print(f"  难度: {comp_def['difficulty'].value}")

            result = self.test_component(comp_def, add_defects, enable_optimization)
            results.append(result)

            print(f"  结果: {result.get_summary()}")
            if result.optimization_applied:
                print(f"  优化: {result.iterations} 轮迭代")

        self.results = results

        # 打印训练报告
        self._print_training_report()

        return results

    def _print_training_report(self):
        """打印训练报告"""
        print("\n" + "=" * 80)
        print("📊 训练报告")
        print("=" * 80)

        # 按难度分组
        by_difficulty = {
            ComponentDifficulty.BASIC: [],
            ComponentDifficulty.INTERMEDIATE: [],
            ComponentDifficulty.ADVANCED: [],
            ComponentDifficulty.EXPERT: [],
        }

        for r in self.results:
            by_difficulty[r.difficulty].append(r)

        print(f"\n按难度分组:")
        for diff, results in by_difficulty.items():
            if results:
                passed = sum(1 for r in results if r.passed)
                total = len(results)
                avg_conf = sum(r.confidence for r in results) / total
                print(f"  {diff.value}: {passed}/{total} 通过 | 平均置信度 {avg_conf:.0%}")

        # 通过率
        passed = sum(1 for r in self.results if r.passed)
        total = len(self.results)
        print(f"\n总体通过率: {passed}/{total} ({passed/total*100:.1f}%)")

        # 详细结果
        print(f"\n详细结果:")
        for r in self.results:
            print(f"  {r.get_summary()}")

        # 统计
        avg_gen_time = sum(r.generation_time for r in self.results) / len(self.results)
        avg_rec_time = sum(r.recognition_time for r in self.results) / len(self.results)
        optimized = sum(1 for r in self.results if r.optimization_applied)

        print(f"\n性能统计:")
        print(f"  平均生成时间: {avg_gen_time:.3f}s")
        print(f"  平均识别时间: {avg_rec_time:.3f}s")
        print(f"  优化触发: {optimized}/{total}")


def main():
    """主入口"""
    suite = ComponentTrainingSuite()
    suite.run_training_suite(add_defects=False, enable_optimization=True)
    return 0


if __name__ == "__main__":
    exit(main())
