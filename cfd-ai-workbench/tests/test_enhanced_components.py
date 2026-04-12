#!/usr/bin/env python3
"""
扩展部件训练测试套件

测试新增和改进的部件类型。
"""

import sys
import time
from pathlib import Path
from typing import List, Dict, Any

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.multi_agent.task_coordinator import TaskCoordinator, Task, TaskPriority
from services.multi_agent.teams import CADRecognizerTeam
from services.cad_semantic_parser.aircraft_components import AircraftComponentType
from services.geometry_generator.enhanced_components import (
    ExpandedComponentGenerator,
    ComponentQuality,
    export_component,
)


class EnhancedComponentTest:
    """增强部件测试"""

    def __init__(self):
        self.coordinator = TaskCoordinator("ENHANCED-COMP-TEST")
        self.generator = ExpandedComponentGenerator(quality=ComponentQuality.STANDARD)

        from services.multi_agent.teams import GeometryGeneratorTeam
        self.coordinator.register_team(GeometryGeneratorTeam("GEO-GEN"))
        self.coordinator.register_team(CADRecognizerTeam("CAD-REC"))

        self.results = []

    def get_test_components(self) -> List[Dict[str, Any]]:
        """获取所有测试部件"""
        return [
            # 改进的现有部件
            {
                "name": "fuselage_enhanced",
                "type": AircraftComponentType.FUSELAGE,
                "category": "improved",
                "generator": lambda: self.generator.generate_fuselage(add_windows=True, add_cockpit=True),
            },
            {
                "name": "wing_enhanced",
                "type": AircraftComponentType.WING_MAIN,
                "category": "improved",
                "generator": lambda: self.generator.generate_wing(add_aileron=True),
            },
            {
                "name": "h_stab_enhanced",
                "type": AircraftComponentType.HORIZONTAL_STABILIZER,
                "category": "improved",
                "generator": lambda: self.generator.generate_horizontal_stab(add_elevator=True),
            },
            {
                "name": "v_stab_enhanced",
                "type": AircraftComponentType.VERTICAL_STABILIZER,
                "category": "improved",
                "generator": lambda: self.generator.generate_vertical_stab(add_rudder=True),
            },
            {
                "name": "flap_enhanced",
                "type": AircraftComponentType.FLAP_TE,
                "category": "improved",
                "generator": lambda: self.generator.generate_flap(slotted=False),
            },
            {
                "name": "flap_slotted",
                "type": AircraftComponentType.FLAP_SLOTTED,
                "category": "improved",
                "generator": lambda: self.generator.generate_flap(slotted=True),
            },
            {
                "name": "nacelle_enhanced",
                "type": AircraftComponentType.NACELLE,
                "category": "improved",
                "generator": lambda: self.generator.generate_nacelle(add_fan=True),
            },

            # 新增部件类型
            {
                "name": "landing_gear_main",
                "type": AircraftComponentType.LANDING_GEAR_STRUT,
                "category": "new",
                "generator": lambda: self.generator.generate_landing_gear_main(),
            },
            {
                "name": "landing_gear_nose",
                "type": AircraftComponentType.LANDING_GEAR_STRUT,
                "category": "new",
                "generator": lambda: self.generator.generate_landing_gear_nose(),
            },
            {
                "name": "passenger_door",
                "type": AircraftComponentType.DOOR_LANDING_GEAR,  # 最接近的类型
                "category": "new",
                "generator": lambda: self.generator.generate_passenger_door(),
            },
            {
                "name": "cargo_door",
                "type": AircraftComponentType.DOOR_LANDING_GEAR,
                "category": "new",
                "generator": lambda: self.generator.generate_cargo_door(),
            },
            {
                "name": "apu",
                "type": AircraftComponentType.NACELLE,  # 最接近的类型
                "category": "new",
                "generator": lambda: self.generator.generate_apu(),
            },
            {
                "name": "antenna_vhf",
                "type": AircraftComponentType.UNKNOWN,  # 天线可能识别为未知
                "category": "new",
                "generator": lambda: self.generator.generate_antenna_vhf(),
            },
            {
                "name": "antenna_satcom",
                "type": AircraftComponentType.UNKNOWN,
                "category": "new",
                "generator": lambda: self.generator.generate_antenna_satcom(),
            },
            {
                "name": "winglet",
                "type": AircraftComponentType.WINGLET,
                "category": "new",
                "generator": lambda: self.generator.generate_winglet(),
            },
            {
                "name": "slat",
                "type": AircraftComponentType.SLAT_LE,
                "category": "new",
                "generator": lambda: self.generator.generate_slat(),
            },
            {
                "name": "spoiler",
                "type": AircraftComponentType.SPOILER,
                "category": "new",
                "generator": lambda: self.generator.generate_spoiler(),
            },

            # 完整飞机
            {
                "name": "aircraft_narrow_body_enhanced",
                "type": AircraftComponentType.FUSELAGE,
                "category": "complete",
                "generator": lambda: self.generator.generate_complete_aircraft_enhanced("narrow_body"),
            },
            {
                "name": "aircraft_wide_body_enhanced",
                "type": AircraftComponentType.FUSELAGE,
                "category": "complete",
                "generator": lambda: self.generator.generate_complete_aircraft_enhanced("wide_body"),
            },
        ]

    def run_test(self, component_def: Dict[str, Any]) -> Dict[str, Any]:
        """测试单个部件"""
        print(f"\n{'='*60}")
        print(f"测试: {component_def['name']}")
        print(f"  类型: {component_def['type'].value}")
        print(f"  类别: {component_def['category']}")
        print(f"{'='*60}")

        result = {
            "name": component_def["name"],
            "expected_type": component_def["type"],
            "category": component_def["category"],
            "success": False,
            "matched_type": None,
            "confidence": 0,
            "component_count": 0,
            "generation_time": 0,
            "recognition_time": 0,
        }

        # 生成部件
        print("  [1/3] 生成几何...")
        start = time.time()
        try:
            shape = component_def["generator"]()
            result["generation_time"] = time.time() - start
            print(f"       生成完成 ({result['generation_time']:.3f}s)")
        except Exception as e:
            print(f"       生成失败: {e}")
            return result

        # 导出
        try:
            step_file = export_component(shape, component_def["name"])
            print(f"       导出: {step_file.name}")
        except Exception as e:
            print(f"       导出失败: {e}")
            return result

        # 识别
        print("  [2/3] CAD 识别...")
        start = time.time()

        task = self.coordinator.create_task(
            task_type="recognize_cad",
            description=f"识别 {component_def['name']}",
            input_data={"step_file": str(step_file)},
            priority=TaskPriority.HIGH,
        )

        self.coordinator.assign_task(task.task_id)
        task_result = self.coordinator.execute_task(task.task_id)

        result["recognition_time"] = time.time() - start
        result["success"] = task_result.success
        result["confidence"] = task_result.quality_score
        result["component_count"] = task_result.output_data.get("component_count", 0)

        print(f"       组件数: {result['component_count']}")
        print(f"       置信度: {result['confidence']:.0%}")

        # 类型匹配
        print("  [3/3] 类型匹配...")
        assembly = task_result.output_data.get("assembly")
        if assembly and hasattr(assembly, 'components'):
            best_match = None
            best_conf = 0

            for comp_name, comp in assembly.components.items():
                if hasattr(comp, 'component_type'):
                    if comp.component_type == component_def["type"]:
                        result["matched_type"] = comp.component_type
                        print(f"       ✅ 精确匹配: {comp.component_type.value}")
                        break
                    elif hasattr(comp, 'confidence') and comp.confidence > best_conf:
                        best_conf = comp.confidence
                        best_match = comp.component_type

            if not result["matched_type"] and best_match:
                result["matched_type"] = best_match
                print(f"       ⚠️  近似匹配: {best_match.value}")
            elif not result["matched_type"]:
                print(f"       ❌ 未找到匹配")

        return result

    def run_all_tests(self):
        """运行所有测试"""
        print("\n" + "=" * 70)
        print("🚀 扩展部件训练测试套件")
        print("=" * 70)

        components = self.get_test_components()

        # 按类别分组
        by_category = {
            "improved": [],
            "new": [],
            "complete": [],
        }

        results = []
        for comp_def in components:
            result = self.run_test(comp_def)
            results.append(result)
            by_category[comp_def["category"]].append(result)

        self.results = results

        # 打印报告
        self._print_report(by_category)

        return results

    def _print_report(self, by_category: Dict[str, List[Dict]]):
        """打印测试报告"""
        print("\n" + "=" * 70)
        print("📊 测试报告")
        print("=" * 70)

        # 按类别统计
        for category, category_results in by_category.items():
            if not category_results:
                continue

            print(f"\n【{category.upper()}】")

            passed = sum(1 for r in category_results if r["confidence"] >= 0.6)
            total = len(category_results)
            avg_conf = sum(r["confidence"] for r in category_results) / total

            print(f"  通过: {passed}/{total}")
            print(f"  平均置信度: {avg_conf:.0%}")

            for r in category_results:
                status = "✅" if r["confidence"] >= 0.7 else "⚠️" if r["confidence"] >= 0.5 else "❌"
                matched = r["matched_type"].value if r["matched_type"] else "无"
                print(f"    {status} {r['name']}: {r['confidence']:.0%} | 匹配: {matched}")

        # 总体统计
        all_results = [r for cat_results in by_category.values() for r in cat_results]
        total_passed = sum(1 for r in all_results if r["confidence"] >= 0.6)
        total_avg_conf = sum(r["confidence"] for r in all_results) / len(all_results)

        print(f"\n总体:")
        print(f"  通过率: {total_passed}/{len(all_results)} ({total_passed/len(all_results)*100:.1f}%)")
        print(f"  平均置信度: {total_avg_conf:.0%}")


def main():
    """主入口"""
    test = EnhancedComponentTest()
    test.run_all_tests()
    return 0


if __name__ == "__main__":
    exit(main())
