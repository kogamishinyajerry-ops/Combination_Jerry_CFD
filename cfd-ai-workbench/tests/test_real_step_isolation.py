#!/usr/bin/env python3
"""
真实 STEP 文件信息隔离验证测试

验证几何生成团队与 CAD 识别团队之间的信息隔离。

测试场景：
1. 几何生成团队生成带缺陷的 CAD 模型
2. CAD 识别团队在不知情的情况下识别组件
3. 测试验证团队对比识别结果与真实情况
4. 验证没有信息泄露
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from services.multi_agent.task_coordinator import TaskCoordinator, Task, TaskPriority, TaskResult
from services.multi_agent.teams import GeometryGeneratorTeam, CADRecognizerTeam
from services.multi_agent.retrospective import Retrospective
from services.geometry_generator import (
    GeometryGenerator,
    GeometrySpec,
    AircraftType,
    DefectConfig,
    DefectType,
)


class IsolationValidator:
    """信息隔离验证器"""

    def __init__(self):
        self.coordinator = TaskCoordinator("ISOLATION-TEST")
        self.retrospective = Retrospective()

        # 注册团队
        self.coordinator.register_team(GeometryGeneratorTeam("GEO-GEN"))
        self.coordinator.register_team(CADRecognizerTeam("CAD-REC"))

        # 验证记录
        self.isolation_violations = []
        self.data_leaks = []

    def generate_test_geometry(self) -> tuple[Path, dict]:
        """
        生成测试几何（由几何生成团队独立完成）

        Returns:
            (step_file_path, ground_truth)
        """
        print("\n" + "=" * 70)
        print("🔧 阶段 1: 几何生成团队独立工作")
        print("=" * 70)

        # 创建带缺陷的几何规格
        spec = GeometrySpec(
            aircraft_type=AircraftType.NARROW_BODY,
            fuselage_length=12.0,
            wing_span=15.0,
        )

        # 故意注入缺陷
        defect_config = DefectConfig(
            defect_types=[
                DefectType.SHARP_EDGES,
                DefectType.MICRO_FACES,
                DefectType.TOLERANCE_GAPS,
                DefectType.NON_MANIFOLD_EDGES,
            ],
            severity=0.7,
            random_seed=42,
        )

        generator = GeometryGenerator(seed=42)
        aircraft = generator.generate_aircraft(spec, defect_config)

        # 导出 STEP 文件
        output_dir = Path("test geometries/isolation_test")
        output_dir.mkdir(parents=True, exist_ok=True)
        step_file = output_dir / "test_aircraft_with_defects.step"

        generator.export_step(aircraft, step_file)

        # 获取质量报告（作为 ground truth）
        quality_report = generator.get_quality_report()

        # Ground truth - 只有测试验证团队知道
        ground_truth = {
            "defects": {
                "sharp_edges": quality_report.sharp_edges,
                "micro_faces": quality_report.micro_faces,
                "non_manifold_edges": quality_report.non_manifold_edges,
                "degenerate_faces": quality_report.degenerate_faces,
            },
            "quality_score": quality_report.quality_score,
            "total_issues": (
                quality_report.sharp_edges +
                quality_report.micro_faces +
                quality_report.non_manifold_edges +
                quality_report.degenerate_faces
            ),
            "defects_injected": quality_report.defects_injected,
        }

        print(f"\n✅ 几何生成完成: {step_file.name}")
        print(f"   文件位置: {step_file}")
        print(f"   文件大小: {step_file.stat().st_size / 1024:.1f} KB")
        print(f"\n📊 Ground Truth (仅测试团队可见):")
        print(f"   尖锐边缘: {ground_truth['defects']['sharp_edges']}")
        print(f"   微小面: {ground_truth['defects']['micro_faces']}")
        print(f"   非流形边: {ground_truth['defects']['non_manifold_edges']}")
        print(f"   退化面: {ground_truth['defects']['degenerate_faces']}")
        print(f"   质量分数: {ground_truth['quality_score']:.0%}")
        print(f"   总缺陷数: {ground_truth['total_issues']}")
        print(f"   注入的缺陷: {', '.join(ground_truth['defects_injected'])}")

        return step_file, ground_truth

    def test_cad_recognition_isolation(self, step_file: Path, ground_truth: dict) -> dict:
        """
        测试 CAD 识别团队的信息隔离

        验证：CAD 识别团队只能看到 STEP 文件，不能访问 ground truth
        """
        print("\n" + "=" * 70)
        print("🔍 阶段 2: CAD 识别团队独立分析")
        print("=" * 70)

        # 创建 CAD 识别任务
        task = self.coordinator.create_task(
            task_type="recognize_cad",
            description="识别飞机组件（无 ground truth）",
            input_data={"step_file": str(step_file)},
            priority=TaskPriority.HIGH,
        )

        # 执行任务
        self.coordinator.assign_task(task.task_id)
        result = self.coordinator.execute_task(task.task_id)

        print(f"\n📋 CAD 识别结果:")
        print(f"   组件数量: {result.output_data.get('component_count', 0)}")
        print(f"   识别置信度: {result.output_data.get('confidence', 0):.0%}")
        print(f"   覆盖率: {result.output_data.get('coverage', 0):.0%}")

        # 验证信息隔离
        isolation_check = self._verify_isolation(result, ground_truth)

        return {
            "result": result,
            "isolation_check": isolation_check,
        }

    def _verify_isolation(self, result: TaskResult, ground_truth: dict) -> dict:
        """验证信息隔离"""
        print("\n🔒 信息隔离验证:")

        passed = True
        violations = []

        # 检查 1: 结果中不应包含 ground truth 数据
        output_keys = str(result.output_data.keys())
        sensitive_keywords = ['ground_truth', 'defects_known', 'injected_defects', 'known_issues']

        for keyword in sensitive_keywords:
            if keyword in output_keys.lower() or keyword in str(result.output_data).lower():
                violations.append(f"检测到敏感关键词: {keyword}")
                passed = False

        # 检查 2: 识别团队不应知道缺陷位置
        if 'defect_locations' in result.output_data:
            violations.append("结果包含缺陷位置信息（可能泄露）")
            passed = False

        # 检查 3: 质量分数应来自独立分析，不是直接获取
        if result.quality_score == ground_truth['quality_score']:
            violations.append(f"质量分数完全匹配 (可能是直接获取而非分析)")

        if violations:
            print("   ❌ 发现潜在信息泄露:")
            for v in violations:
                print(f"      - {v}")
        else:
            print("   ✅ 信息隔离验证通过")
            print("      - 无 ground truth 泄露")
            print("      - 无缺陷位置泄露")
            print("      - 质量分数独立计算")

        return {
            "passed": passed,
            "violations": violations,
        }

    def test_data_flow_integrity(self, step_file: Path) -> dict:
        """测试数据流完整性"""
        print("\n" + "=" * 70)
        print("🔄 阶段 3: 数据流完整性验证")
        print("=" * 70)

        # 模拟完整工作流
        workflow = [
            {
                "id": "geometry",
                "type": "generate_geometry",
                "desc": "生成几何",
                "data": {"spec": {}},
                "priority": TaskPriority.HIGH,
            },
            {
                "id": "cad_recognition",
                "type": "recognize_cad",
                "desc": "CAD 识别",
                "data": {},
                "priority": TaskPriority.HIGH,
                "depends": ["geometry"],
            },
        ]

        # 执行工作流
        results = self.coordinator.run_workflow(workflow)

        print("\n📊 数据流验证:")
        print(f"   几何任务: {'✅' if results else '❌'}")
        print(f"   CAD识别任务: {'✅' if len(results) >= 2 else '❌'}")

        # 验证数据传递
        geometry_result = None
        cad_result = None

        for task_id, result in results.items():
            if result.team_id == "GEO-GEN":
                geometry_result = result
            elif result.team_id == "CAD-REC":
                cad_result = result

        data_flow_ok = True
        if geometry_result:
            step_file = geometry_result.output_data.get("step_file")
            if geometry_result.file_outputs:
                print(f"   几何输出文件: {geometry_result.file_outputs[0].name}")
            elif step_file:
                print(f"   几何输出文件: {Path(step_file).name}")
            else:
                print("   ❌ 几何任务无文件输出")
                data_flow_ok = False
        else:
            print("   ❌ 几何任务未执行")
            data_flow_ok = False

        if cad_result:
            print(f"   CAD 识别成功: {cad_result.success}")
            # 验证 CAD 识别是否接收到了几何输出
            if geometry_result and data_flow_ok:
                step_file = geometry_result.output_data.get("step_file")
                cad_input = cad_result.output_data.get("input_step_file", "")
                if step_file and (step_file in cad_input or Path(step_file).name in cad_input):
                    print(f"   ✅ 数据传递验证通过")
        else:
            print("   ❌ CAD 识别任务未执行")
            data_flow_ok = False

        return {
            "passed": data_flow_ok,
            "geometry_result": geometry_result,
            "cad_result": cad_result,
        }

    def run_full_test(self):
        """运行完整隔离测试"""
        print("\n" + "=" * 70)
        print("🛡️  真实 STEP 文件信息隔离测试")
        print("=" * 70)

        # 阶段 1: 生成测试几何
        step_file, ground_truth = self.generate_test_geometry()

        # 阶段 2: 测试 CAD 识别隔离
        cad_test = self.test_cad_recognition_isolation(step_file, ground_truth)

        # 阶段 3: 测试数据流完整性
        flow_test = self.test_data_flow_integrity(step_file)

        # 最终报告
        print("\n" + "=" * 70)
        print("📋 测试总结报告")
        print("=" * 70)

        all_passed = (
            cad_test["isolation_check"]["passed"] and
            flow_test["passed"]
        )

        print(f"\n信息隔离验证: {'✅ 通过' if cad_test['isolation_check']['passed'] else '❌ 失败'}")
        print(f"数据流完整性: {'✅ 通过' if flow_test['passed'] else '❌ 失败'}")
        print(f"\n总体结果: {'✅ 所有测试通过' if all_passed else '❌ 存在问题'}")

        if not all_passed:
            print("\n发现的问题:")
            if not cad_test["isolation_check"]["passed"]:
                for v in cad_test["isolation_check"]["violations"]:
                    print(f"  - {v}")
            if not flow_test["passed"]:
                print(f"  - 数据流验证失败")

        return all_passed


def main():
    """主入口"""
    validator = IsolationValidator()
    success = validator.run_full_test()

    return 0 if success else 1


if __name__ == "__main__":
    exit(main())
