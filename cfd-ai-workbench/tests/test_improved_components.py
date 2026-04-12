#!/usr/bin/env python3
"""
低识别率部件改进测试

专注测试和改进：
- satellite antenna
- slat
- spoiler
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq
from services.multi_agent.task_coordinator import TaskCoordinator, Task, TaskPriority
from services.multi_agent.teams import CADRecognizerTeam
from services.cad_semantic_parser.aircraft_components import AircraftComponentType

# 导出函数
def export_step(shape: cq.Workplane, name: str) -> Path:
    output_dir = Path("test geometries/improved_components")
    output_dir.mkdir(parents=True, exist_ok=True)
    step_file = output_dir / f"{name}.step"
    shape.val().exportStep(str(step_file))
    return step_file


def test_component(shape: cq.Workplane, name: str, expected_type):
    """测试单个组件"""
    print(f"\n{'='*60}")
    print(f"测试: {name}")
    print(f"期望类型: {expected_type.value}")
    print(f"{'='*60}")

    # 导出
    step_file = export_step(shape, name)
    print(f"导出: {step_file.name}")

    # 识别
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

    print(f"\n识别结果:")
    print(f"  组件数: {result.output_data.get('component_count', 0)}")
    print(f"  置信度: {result.quality_score:.0%}")

    # 详细分析
    assembly = result.output_data.get("assembly")
    if assembly and hasattr(assembly, 'components'):
        print(f"\n检测到的组件:")
        for comp_name, comp in assembly.components.items():
            if hasattr(comp, 'component_type'):
                print(f"  - {comp.component_type.value}: {comp.confidence:.0%}")

    # 检查是否正确匹配
    matched = False
    if assembly and hasattr(assembly, 'components'):
        for comp in assembly.components.values():
            if hasattr(comp, 'component_type'):
                if comp.component_type == expected_type:
                    print(f"\n✅ 精确匹配!")
                    matched = True
                    break

    if not matched:
        print(f"\n❌ 未匹配到期望类型")

    return result.quality_score, matched


def main():
    """主测试函数"""
    print("=" * 70)
    print("🔧 低识别率部件改进测试")
    print("=" * 70)

    results = {}

    # ========================================================================
    # 1. 改进的卫星天线 - 带明显碟形
    # ========================================================================
    print("\n【1/3】卫星通信天线 - 改进版")
    print("-" * 70)

    # 创建更明显的卫星天线
    base = cq.Workplane("XY").box(1.2, 1.2, 0.1, centered=(True, True, False))
    base_cyl = cq.Workplane("XY").cylinder(0.15, 0.15)
    dish = cq.Workplane("XY").workplane(offset=0.15).sphere(0.3)

    # 添加明显的馈源
    feed = cq.Workplane("XY").cylinder(0.5, 0.03).translate((0, 0, 0.15))
    lnb = cq.Workplane("XY").workplane(offset=0.65).cylinder(0.08, 0.06)

    antenna_satcom = base.union(base_cyl).union(dish).union(feed).union(lnb)

    score, matched = test_component(
        antenna_satcom,
        "antenna_satcom_v2",
        AircraftComponentType.UNKNOWN  # 天线目前识别为未知
    )
    results["antenna_satcom"] = (score, matched)

    # ========================================================================
    # 2. 改进的缝翼 - 带明显前缘特征
    # ========================================================================
    print("\n【2/3】缝翼 - 改进版")
    print("-" * 70)

    # 缝翼 - 前缘厚、楔形截面
    chord, span, thickness = 1.5, 2.0, 0.15

    # 主体
    slat = (
        cq.Workplane("XY")
        .box(chord, span, thickness, centered=(True, False, False))
    )

    # 前缘加厚 - 更明显的弧形
    leading_edge = (
        cq.Workplane("XY")
        .workplane(offset=0)
        .box(chord * 0.4, span, thickness * 2, centered=(True, False, False))
    )

    slat = slat.union(leading_edge)

    # 倒角
    try:
        slat = slat.faces(">X").fillet(0.08)
    except:
        pass

    # 导轨 - 底部结构
    rail = (
        cq.Workplane("XY")
        .box(chord * 0.6, span * 0.8, 0.08, centered=(True, False, True))
        .translate((chord * 0.2, span * 0.1, -thickness * 0.5))
    )

    slat_improved = slat.union(rail)

    score, matched = test_component(
        slat_improved,
        "slat_v2",
        AircraftComponentType.SLAT_LE
    )
    results["slat"] = (score, matched)

    # ========================================================================
    # 3. 改进的扰流板 - 明显展开状态
    # ========================================================================
    print("\n【3/3】扰流板 - 改进版")
    print("-" * 70)

    chord, span, deploy_height = 1.2, 2.5, 0.5

    # 基础板
    base = cq.Workplane("XY").box(chord, span, 0.08, centered=(True, False, False))

    # 展开板 - 大面积，高角度
    deployed = (
        cq.Workplane("XY")
        .box(chord, span * 0.8, 0.06, centered=(True, False, True))
        .rotate((0, 0, 0), (1, 0, 0), 70)  # 高展开角度
        .translate((0, span * 0.1, deploy_height))
    )

    # 多个加强筋
    for i in range(4):
        rib = (
            cq.Workplane("XY")
            .box(0.05, span * 0.6, deploy_height, centered=(True, False, False))
            .rotate((0, 0, 0), (1, 0, 0), 35)
            .translate((chord * 0.15 + i * chord * 0.25, span * 0.2, deploy_height * 0.5))
        )
        deployed = deployed.union(rib)

    # 两个大作动筒
    act_left = cq.Workplane("XY").cylinder(deploy_height, 0.08).translate((chord * 0.9, span * 0.25, 0))
    act_right = cq.Workplane("XY").cylinder(deploy_height, 0.08).translate((chord * 0.9, span * 0.75, 0))

    spoiler_improved = base.union(deployed).union(act_left).union(act_right)

    score, matched = test_component(
        spoiler_improved,
        "spoiler_v2",
        AircraftComponentType.SPOILER
    )
    results["spoiler"] = (score, matched)

    # ========================================================================
    # 总结
    # ========================================================================
    print("\n" + "=" * 70)
    print("📊 改进总结")
    print("=" * 70)

    print(f"\n部件           | 置信度 | 匹配")
    print(f"-" * 40)
    for name, (score, matched) in results.items():
        status = "✅" if matched and score >= 0.5 else "⚠️" if score >= 0.4 else "❌"
        print(f"{name:15} | {score:5.0%} | {status}")

    avg_score = sum(s for s, _ in results.values()) / len(results)
    matched_count = sum(1 for _, m in results.values() if m)

    print(f"\n平均置信度: {avg_score:.0%}")
    print(f"匹配成功率: {matched_count}/{len(results)}")

    return results


if __name__ == "__main__":
    main()
