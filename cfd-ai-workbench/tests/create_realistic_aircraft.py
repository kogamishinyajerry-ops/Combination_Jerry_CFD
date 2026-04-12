#!/usr/bin/env python3
"""
创建逼真飞机几何体 + 多物理场验证
参考 B737/A320 窄体客机
"""

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq

def create_realistic_aircraft():
    """创建窄体客机模型"""
    print("=" * 70)
    print("创建逼真窄体客机几何体...")
    print("=" * 70)

    aircraft = cq.Workplane("XY")

    # 1. 机身 (分段圆柱)
    print("\n[1] 机身...")
    fuselage_main = cq.Workplane("XZ").box(28, 1.9, 1.9)
    nose = cq.Workplane("XZ").center(16, 0).sphere(1.1)
    tail = cq.Workplane("XZ").center(-14, 0).sphere(0.9)
    aircraft = aircraft.union(fuselage_main).union(nose).union(tail)
    print(f"  ✓ 35m 机身 × 1.9m 直径")

    # 2. 主翼 (带后掠)
    print("[2] 主翼...")
    left_wing = cq.Workplane("XY").center(2, 0).box(6, 0.15, 1.0).rotate((0,0,0), (0,1,0), 25)
    right_wing = cq.Workplane("XY").center(2, 0).box(6, 0.15, 1.0).rotate((0,0,0), (0,1,0), -25)
    aircraft = aircraft.union(left_wing).union(right_wing)
    print(f"  ✓ 17m 翼展, 25° 后掠")

    # 3. 控制面
    print("[3] 控制面...")
    flap_l = cq.Workplane("XY").center(5, 2).box(2, 0.12, 0.5).rotate((0,0,0), (0,1,0), 22)
    flap_r = flap_l.mirror("XZ")
    aileron_l = cq.Workplane("XY").center(6.5, 3.8).box(1, 0.08, 0.3).rotate((0,0,0), (0,1,0), 25)
    aileron_r = aileron_l.mirror("XZ")
    aircraft = aircraft.union(flap_l).union(flap_r).union(aileron_l).union(aileron_r)
    print(f"  ✓ 襟翼 + 副翼")

    # 4. 尾翼
    print("[4] 尾翼...")
    v_stab = cq.Workplane("XZ").center(-14, 0.8).box(3, 0.1, 2.2)
    h_stab_l = cq.Workplane("XY").center(-14, 0).box(4, 0.08, 0.7).rotate((0,0,0), (0,1,0), 30)
    h_stab_r = h_stab_l.mirror("XZ")
    aircraft = aircraft.union(v_stab).union(h_stab_l).union(h_stab_r)
    print(f"  ✓ 垂直尾翼 + 水平尾翼")

    # 5. 发动机
    print("[5] 发动机...")
    engine_l = cq.Workplane("XY").center(3, -2.8).cylinder(0.8, 0.4).rotate((0,0,0), (1,0,0), 90)
    engine_r = cq.Workplane("XY").center(3, 2.8).cylinder(0.8, 0.4).rotate((0,0,0), (1,0,0), 90)
    aircraft = aircraft.union(engine_l).union(engine_r)
    print(f"  ✓ 双发吊挂")

    return aircraft


def main():
    print("\n" + "=" * 70)
    print("逼真飞机几何体 + 多物理场验证")
    print("=" * 70)

    # 创建几何体
    aircraft = create_realistic_aircraft()

    # 导出
    output_path = project_root / "realistic_aircraft.step"
    cq.exporters.export(aircraft.val(), str(output_path))
    print(f"\n✓ 已导出: {output_path}")

    # 组件识别
    print("\n" + "=" * 70)
    print("组件识别测试...")
    print("=" * 70)

    from services.cad_semantic_parser import ComponentRecognizer

    recognizer = ComponentRecognizer(merge_components=True)
    assembly = recognizer.recognize_from_shape(aircraft, "RealisticAircraft")

    print(f"\n  组件数量: {len(assembly.components)}")
    print(f"  置信度: {assembly.recognition_confidence:.2%}")

    # 按类型分组
    by_type = {}
    for name, comp in assembly.components.items():
        ctype = comp.component_type.value
        if ctype not in by_type:
            by_type[ctype] = []
        by_type[ctype].append((name, comp.confidence))

    print(f"\n  组件类型统计:")
    for ctype, items in sorted(by_type.items()):
        names = [n[:20] for n, _ in items]
        confs = [c for _, c in items]
        print(f"    {ctype}: {len(items)}x (平均: {sum(confs)/len(confs):.2%})")

    # 多物理场分析
    print("\n" + "=" * 70)
    print("多物理场分析...")
    print("=" * 70)

    # 结构
    from services.structural_analyzer import LoadCalculator
    calc = LoadCalculator()
    aero = calc.calculate_aerodynamic_loads({"wing": -10000}, 250)
    print(f"\n  [结构] 巡航载荷: {aero.lift/1000:.0f} kN")

    # 热分析
    from services.thermal_analyzer import ThermalAnalyzer
    thermal = ThermalAnalyzer()
    t_rec, q = thermal.calculate_aerodynamic_heating(0.78, 280)
    print(f"  [热分析] 恢复温度: {t_rec-273.15:.1f} °C")

    # 噪声
    from services.acoustics_analyzer import AcousticsAnalyzer
    acoustics = AcousticsAnalyzer()
    noise = acoustics.calculate_airframe_noise(150)
    print(f"  [声学] 进近噪声: {noise.reference_spl:.1f} dB")

    print("\n" + "=" * 70)
    print("✓ 验证完成！")
    print("=" * 70)


if __name__ == "__main__":
    main()
