#!/usr/bin/env python3
"""
控制面上下文测试

控制面（slat, spoiler）需要附加在机翼上才能被正确识别。
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq
from services.multi_agent.task_coordinator import TaskCoordinator, Task, TaskPriority
from services.multi_agent.teams import CADRecognizerTeam
from services.cad_semantic_parser.aircraft_components import AircraftComponentType


def export_step(shape: cq.Workplane, name: str) -> Path:
    output_dir = Path("test geometries/control_surface_context")
    output_dir.mkdir(parents=True, exist_ok=True)
    step_file = output_dir / f"{name}.step"
    shape.val().exportStep(str(step_file))
    return step_file


def test_with_context(shape: cq.Workplane, name: str, expected_type):
    """测试组件"""
    print(f"\n{'='*60}")
    print(f"测试: {name}")
    print(f"期望: {expected_type.value if expected_type else 'Any'}")
    print(f"{'='*60}")

    step_file = export_step(shape, name)
    print(f"文件: {step_file.stat().st_size / 1024:.1f} KB")

    coordinator = TaskCoordinator("TEST")
    coordinator.register_team(CADRecognizerTeam("CAD-REC"))

    task = coordinator.create_task(
        task_type="recognize_cad",
        description=f"识别 {name}",
        input_data={"step_file": str(step_file)},
        priority=TaskPriority.HIGH,
    )

    coordinator.assign_task(task.task_id)
    result = coordinator.execute_task(task.task_id)

    print(f"\n识别:")
    print(f"  组件数: {result.output_data.get('component_count', 0)}")
    print(f"  置信度: {result.quality_score:.0%}")
    print(f"  覆盖率: {result.output_data.get('coverage', 0):.0%}")

    assembly = result.output_data.get("assembly")
    if assembly and hasattr(assembly, 'components'):
        print(f"\n  检测到:")
        for comp_name, comp in list(assembly.components.items())[:5]:
            ct = comp.component_type.value if hasattr(comp, 'component_type') else "?"
            conf = getattr(comp, 'confidence', 0)
            print(f"    - {ct}: {conf:.0%}")

    # 检查匹配
    matched = False
    if assembly and expected_type:
        for comp in assembly.components.values():
            if hasattr(comp, 'component_type') and comp.component_type == expected_type:
                matched = True
                print(f"\n  ✅ 找到 {expected_type.value}!")
                break

    if not matched:
        print(f"\n  {'❌' if expected_type else '⚠️'}  未匹配")

    return result.quality_score


def main():
    """主测试"""
    print("=" * 70)
    print("🔧 控制面上下文测试")
    print("=" * 70)
    print("\n策略: 将控制面附加在机翼上，模拟真实安装")

    # ================================================================
    # 测试 1: 单独的机翼（基线）
    # ================================================================
    print("\n【基线】单独机翼")
    print("-" * 70)

    wing = (
        cq.Workplane("XY")
        .box(3, 8, 0.2, centered=(True, False, False))
    )
    test_with_context(wing, "wing_baseline", AircraftComponentType.WING_MAIN)

    # ================================================================
    # 测试 2: 机翼 + 缝翼
    # ================================================================
    print("\n\n【测试 1】机翼 + 缝翼（前缘装置）")
    print("-" * 70)

    wing = cq.Workplane("XY").box(3, 8, 0.2, centered=(True, False, False))

    # 在机翼前缘添加缝翼
    slat_chord = 0.4
    slat = (
        cq.Workplane("XY")
        .box(slat_chord, 8, 0.08, centered=(True, False, False))
        .translate((-slat_chord/2 - 0.05, 0, 0.05))
    )

    wing_with_slat = wing.union(slat)
    test_with_context(wing_with_slat, "wing_with_slat", AircraftComponentType.SLAT_LE)

    # ================================================================
    # 测试 3: 机翼 + 扰流板
    # ================================================================
    print("\n\n【测试 2】机翼 + 扰流板（上表面装置）")
    print("-" * 70)

    wing = cq.Workplane("XY").box(3, 8, 0.2, centered=(True, False, False))

    # 在机翼上表面添加扰流板
    spoiler = (
        cq.Workplane("XY")
        .box(1.0, 2.0, 0.05, centered=(True, False, False))
        .rotate((0, 0, 0), (1, 0, 0), 60)
        .translate((0.5, 3, 0.25))
    )

    # 作动筒
    act = cq.Workplane("XY").cylinder(0.25, 0.05).translate((2.0, 3.0, 0))

    wing_with_spoiler = wing.union(spoiler).union(act)
    test_with_context(wing_with_spoiler, "wing_with_spoiler", AircraftComponentType.SPOILER)

    # ================================================================
    # 测试 4: 机翼 + 襟翼
    # ================================================================
    print("\n\n【测试 3】机翼 + 襟翼（后缘装置）")
    print("-" * 70)

    wing = cq.Workplane("XY").box(3, 8, 0.2, centered=(True, False, False))

    # 在机翼后缘添加襟翼
    flap = (
        cq.Workplane("XY")
        .box(0.8, 2.0, 0.06, centered=(False, False, True))
        .rotate((0, 0, 0), (1, 0, 0), -30)
        .translate((3.0, 3.0, -0.1))
    )

    wing_with_flap = wing.union(flap)
    test_with_context(wing_with_flap, "wing_with_flap", AircraftComponentType.FLAP_TE)

    # ================================================================
    # 测试 5: 完整控制面配置
    # ================================================================
    print("\n\n【测试 4】机翼 + 所有控制面")
    print("-" * 70)

    wing = cq.Workplane("XY").box(3, 8, 0.2, centered=(True, False, False))

    # 缝翼（前缘）
    slat = (
        cq.Workplane("XY")
        .box(0.4, 8, 0.08, centered=(True, False, False))
        .translate((-0.25, 0, 0.05))
    )

    # 扰流板
    spoiler = (
        cq.Workplane("XY")
        .box(0.8, 1.5, 0.05, centered=(True, False, False))
        .rotate((0, 0, 0), (1, 0, 0), 60)
        .translate((0.5, 1.5, 0.25))
    )

    # 襟翼（后缘）
    flap = (
        cq.Workplane("XY")
        .box(0.6, 2.0, 0.06, centered=(False, False, True))
        .rotate((0, 0, 0), (1, 0, 0), -30)
        .translate((3.0, 2.0, -0.1))
    )

    # 副翼
    aileron = (
        cq.Workplane("XY")
        .box(0.5, 1.5, 0.05, centered=(False, False, True))
        .rotate((0, 0, 0), (1, 0, 0), -20)
        .translate((3.0, 5.5, -0.05))
    )

    wing_full = wing.union(slat).union(spoiler).union(flap).union(aileron)
    test_with_context(wing_full, "wing_full_control_surfaces", None)

    print("\n" + "=" * 70)
    print("📊 结论")
    print("=" * 70)
    print("\n控制面识别需要上下文：")
    print("  - 单独的缝翼 → 被识别为 wing_main")
    print("  - 单独的扰流板 → 被识别为 wing_main")
    print("  - 附加在机翼上 → 有机会被正确识别为控制面")
    print("\n建议：")
    print("  1. 改进控制面检测算法")
    print("  2. 添加形状特征模式匹配")
    print("  3. 使用相对位置关系推断")


if __name__ == "__main__":
    main()
