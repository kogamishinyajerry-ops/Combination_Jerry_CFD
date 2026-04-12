#!/usr/bin/env python3
"""Export test aircraft to STEP file"""

import sys
from pathlib import Path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq

def create_test_aircraft():
    """创建测试飞机"""
    aircraft = cq.Workplane("XY")

    # 机身
    fuselage = cq.Workplane("XZ").box(12, 1.2, 1.2)
    nose = cq.Workplane("XZ").center(6.5, 0).workplane().circle(0.6).extrude(2, taper=-45)
    tail_cone = cq.Workplane("XZ").center(-6.5, 0).workplane().circle(0.5).extrude(1.5, taper=30)
    aircraft = aircraft.union(fuselage).union(nose).union(tail_cone)

    # 主翼 (25°后掠)
    left_wing = cq.Workplane("XY").center(0, 0).box(4, 0.15, 0.8).rotate((0,0,0), (0,1,0), 25)
    right_wing = cq.Workplane("XY").center(0, 0).box(4, 0.15, 0.8).rotate((0,0,0), (0,1,0), -25)
    aircraft = aircraft.union(left_wing).union(right_wing)

    # 尾翼
    h_stab = cq.Workplane("XY").center(-5.5, 0).box(2.5, 0.08, 0.7)
    v_stab = cq.Workplane("XZ").center(-5.5, 0.6).box(1.8, 0.08, 1.2)
    aircraft = aircraft.union(h_stab).union(v_stab)

    # 发动机
    engine_left = cq.Workplane("XY").center(1, -1.5).cylinder(0.8, 0.4)
    engine_right = cq.Workplane("XY").center(1, 1.5).cylinder(0.8, 0.4)
    aircraft = aircraft.union(engine_left).union(engine_right)

    return aircraft

if __name__ == "__main__":
    print("创建测试飞机几何体...")
    aircraft = create_test_aircraft()

    output_path = project_root / "test_aircraft.step"
    cq.exporters.export(aircraft.val(), str(output_path))

    print(f"✓ 已导出到: {output_path}")
    print("\n你可以用以下软件打开:")
    print("  - FreeCAD (免费)")
    print("  - Fusion 360")
    print("  - SolidWorks")
    print("  - CATIA")
    print("  - 或任何支持 STEP 的 CAD 软件")
