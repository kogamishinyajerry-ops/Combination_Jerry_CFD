#!/usr/bin/env python3
"""
测试增强的控制面检测器

直接测试 ControlSurfaceDetector 的几何特征检测能力
"""

import sys
from pathlib import Path

project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

import cadquery as cq
from services.cad_semantic_parser.control_surface_detector import (
    ControlSurfaceDetector,
    detect_control_surfaces_from_geometry,
)
from services.cad_semantic_parser.aircraft_components import AircraftComponentType
from services.cad_semantic_parser.component_recognizer import ComponentRecognizer


def create_test_wing_with_slat():
    """创建带缝翼的机翼"""
    # 主机翼
    wing = cq.Workplane("XY").box(3, 8, 0.2, centered=(True, False, False))

    # 缝翼 - 在前缘
    slat = (
        cq.Workplane("XY")
        .box(0.4, 8, 0.08, centered=(True, False, False))
        .translate((-0.25, 0, 0.05))
    )

    return wing.union(slat)


def create_test_wing_with_spoiler():
    """创建带扰流板的机翼"""
    # 主机翼
    wing = cq.Workplane("XY").box(3, 8, 0.2, centered=(True, False, False))

    # 扰流板 - 展开状态
    spoiler = (
        cq.Workplane("XY")
        .box(0.8, 1.5, 0.05, centered=(True, False, False))
        .rotate((0, 0, 0), (1, 0, 0), 60)
        .translate((0.5, 1.5, 0.25))
    )

    return wing.union(spoiler)


def create_test_wing_with_flap():
    """创建带襟翼的机翼"""
    # 主机翼
    wing = cq.Workplane("XY").box(3, 8, 0.2, centered=(True, False, False))

    # 襟翼 - 在后缘
    flap = (
        cq.Workplane("XY")
        .box(0.6, 2.0, 0.06, centered=(False, False, True))
        .rotate((0, 0, 0), (1, 0, 0), -30)
        .translate((3.0, 2.0, -0.1))
    )

    return wing.union(flap)


def extract_faces_and_edges(shape: cq.Workplane):
    """从 CadQuery 形状提取面和边信息"""
    faces = []
    edges = []

    # 提取面
    for i, cq_face in enumerate(shape.val().Faces()):
        area = cq_face.Area()
        cog = cq_face.CenterOfBoundBox()
        geom_type = cq_face.geomType()

        # 获取法向
        normal = (0, 0, 1)
        if geom_type == "PLANE":
            try:
                from OCP.BRepAdaptor import BRepAdaptor_Surface
                from OCP.GeomAbs import GeomAbs_Plane
                wrapped_face = cq_face.wrapped
                adapter = BRepAdaptor_Surface(wrapped_face)
                if adapter.GetType() == GeomAbs_Plane:
                    plane = adapter.Plane()
                    n = plane.Axis().Direction()
                    normal = (n.X(), n.Y(), n.Z())
            except:
                pass

        faces.append({
            "face_id": i,
            "area": area,
            "center": (cog.x, cog.y, cog.z),
            "centroid": (cog.x, cog.y, cog.z),
            "normal": normal,
            "surface_type": 0 if geom_type == "PLANE" else 1,
        })

    # 提取边
    for i, cq_edge in enumerate(shape.val().Edges()):
        length = cq_edge.Length()
        geom_type = cq_edge.geomType()

        verts = cq_edge.Vertices()
        if len(verts) >= 2:
            start_point = (verts[0].X, verts[0].Y, verts[0].Z)
            end_point = (verts[1].X, verts[1].Y, verts[1].Z)
        else:
            start_point = (0, 0, 0)
            end_point = (0, 0, 0)

        edges.append({
            "edge_id": i,
            "edge_type": 1 if geom_type == "LINE" else 0,
            "curve_type": "line" if geom_type == "LINE" else geom_type.lower(),
            "is_linear": geom_type == "LINE",  # 修复：添加 is_linear 字段
            "length": length,
            "curvature": 0.0 if geom_type == "LINE" else 1.0,
            "start_point": start_point,
            "end_point": end_point,
            "vertices": [{"x": p[0], "y": p[1], "z": p[2]} for p in [start_point, end_point]],
        })

    return faces, edges


def test_detector(name: str, shape: cq.Workplane, expected_types: list):
    """测试控制面检测器"""
    print(f"\n{'='*60}")
    print(f"测试: {name}")
    print(f"期望类型: {[t.value for t in expected_types]}")
    print(f"{'='*60}")

    # 首先使用 ComponentRecognizer 获取已知组件
    recognizer = ComponentRecognizer(merge_components=True)
    assembly = recognizer.recognize_from_shape(shape)

    print(f"\n组件识别结果:")
    for comp_name, comp in assembly.components.items():
        ct = comp.component_type.value if hasattr(comp, 'component_type') else "?"
        conf = getattr(comp, 'confidence', 0)
        print(f"  - {ct}: {conf:.0%}")

    # 提取面和边
    faces, edges = extract_faces_and_edges(shape)
    print(f"\n几何信息: {len(faces)} 面, {len(edges)} 边")

    # 创建已知组件字典
    known_components = {name: comp for name, comp in assembly.components.items()}

    # 运行控制面检测器
    detector = ControlSurfaceDetector()

    # 直接调用边分析函数进行调试
    print("\n直接边分析测试:")
    wing_comp = None
    for comp_name, comp in known_components.items():
        if hasattr(comp, 'component_type') and comp.component_type == AircraftComponentType.WING_MAIN:
            wing_comp = comp
            break

    if wing_comp:
        wing_bbox = getattr(wing_comp, 'bounding_box', None)
        if wing_bbox:
            print(f"  Wing bbox: {wing_bbox}")
            edge_results = detector._detect_by_edge_analysis(edges, faces, wing_bbox, known_components)
            print(f"  边分析结果: {len(edge_results)} 个")
            for er in edge_results:
                print(f"    - {er.component_type.value}: {er.confidence:.0%}")

    # 调试：打印wing组件信息
    print("\n已知组件详情:")
    for comp_name, comp in known_components.items():
        ct = comp.component_type.value if hasattr(comp, 'component_type') else "?"
        bbox = getattr(comp, 'bounding_box', None)
        centroid = getattr(comp, 'centroid', None)
        print(f"  - {comp_name}: type={ct}")
        if bbox:
            print(f"    bbox: ({bbox[0]:.2f}, {bbox[1]:.2f}, {bbox[2]:.2f}) -> ({bbox[3]:.2f}, {bbox[4]:.2f}, {bbox[5]:.2f})")
        if centroid:
            print(f"    centroid: ({centroid[0]:.2f}, {centroid[1]:.2f}, {centroid[2]:.2f})")

    # 调试：打印面信息
    print(f"\n面详情 (所有面):")
    for i, face in enumerate(faces):
        center = face.get("center", face.get("centroid", (0, 0, 0)))
        normal = face.get("normal", (0, 0, 0))
        print(f"  Face {i}: center=({center[0]:.2f}, {center[1]:.2f}, {center[2]:.2f}), normal=({normal[0]:.2f}, {normal[1]:.2f}, {normal[2]:.2f})")

    # 调试：打印边信息
    print(f"\n边详情 (所有边):")
    for i, edge in enumerate(edges):
        start = edge.get("start_point", (0, 0, 0))
        end = edge.get("end_point", (0, 0, 0))
        is_linear = edge.get("is_linear", False)
        curve_type = edge.get("curve_type", "unknown")
        length = edge.get("length", 0)
        mid_x = (start[0] + end[0]) / 2
        print(f"  Edge {i}: {curve_type:10} linear={is_linear} len={length:.2f} mid_x={mid_x:.2f}")

    # 手动检查几何特征检测
    print("\n手动检查几何特征:")

    # 获取wing bounding box
    wing_comp = None
    for comp_name, comp in known_components.items():
        if hasattr(comp, 'component_type') and comp.component_type == AircraftComponentType.WING_MAIN:
            wing_comp = comp
            break

    if wing_comp:
        wing_bbox = getattr(wing_comp, 'bounding_box', None)
        if wing_bbox:
            print(f"  Wing bbox: ({wing_bbox[0]:.2f}, {wing_bbox[1]:.2f}, {wing_bbox[2]:.2f}) -> ({wing_bbox[3]:.2f}, {wing_bbox[4]:.2f}, {wing_bbox[5]:.2f})")

            # 检查缝翼条件：前面有面吗？
            wing_x_min = wing_bbox[0]
            le_faces = []
            for face in faces:
                center = face.get("center") or face.get("centroid")
                if center and center[0] < wing_x_min:
                    le_faces.append(center)
            print(f"  前缘前面的面数: {len(le_faces)}")
            if le_faces:
                for i, c in enumerate(le_faces[:3]):
                    print(f"    Face {i}: ({c[0]:.2f}, {c[1]:.2f}, {c[2]:.2f})")

            # 检查扰流板条件：上面有面吗？
            wing_z_max = wing_bbox[5]
            above_faces = []
            for face in faces:
                center = face.get("center") or face.get("centroid")
                if center and center[2] > wing_z_max + 0.1:
                    above_faces.append(center)
            print(f"  上面的面数: {len(above_faces)}")
            if above_faces:
                for i, c in enumerate(above_faces[:3]):
                    print(f"    Face {i}: ({c[0]:.2f}, {c[1]:.2f}, {c[2]:.2f})")

            # 检查襟翼条件：后面有面吗？
            wing_x_max = wing_bbox[3]
            te_faces = []
            for face in faces:
                center = face.get("center") or face.get("centroid")
                if center and center[0] > wing_x_max:
                    te_faces.append(center)
            print(f"  后缘后面的面数: {len(te_faces)}")
            if te_faces:
                for i, c in enumerate(te_faces[:3]):
                    print(f"    Face {i}: ({c[0]:.2f}, {c[1]:.2f}, {c[2]:.2f})")

    control_surfaces = detector.detect_control_surfaces(faces, edges, known_components)

    print(f"\n控制面检测结果: {len(control_surfaces)} 个")
    for cs in control_surfaces:
        print(f"  - {cs.component_type.value}: {cs.confidence:.0%}")
        print(f"    尺寸: span={cs.span:.2f}m, chord={cs.chord:.2f}m")
        print(f"    检测方法: {cs.detection_method}")
        if cs.position_indicators:
            print(f"    位置指示: {', '.join(cs.position_indicators)}")

    # 检查匹配 - 修复：使用字符串值匹配而不是枚举
    matched = []
    for expected_type in expected_types:
        expected_value = expected_type.value  # 获取字符串值
        for cs in control_surfaces:
            cs_value = cs.component_type.value  # 获取字符串值
            # 支持部分匹配（如 slat_leading_edge 匹配 slat_leading_edge）
            if expected_value in cs_value or cs_value in expected_value:
                matched.append(expected_type)
                print(f"\n  ✅ 找到 {cs.component_type.value}!")
                break
        else:
            # 没有找到精确匹配，检查是否有近似匹配
            for cs in control_surfaces:
                cs_value = cs.component_type.value
                # 缝翼匹配
                if "slat" in expected_value.lower() and "slat" in cs_value.lower():
                    matched.append(expected_type)
                    print(f"\n  ✅ 找到 {cs.component_type.value}! (部分匹配)")
                    break
                # 扰流板匹配
                elif "spoiler" in expected_value.lower() and "spoiler" in cs_value.lower():
                    matched.append(expected_type)
                    print(f"\n  ✅ 找到 {cs.component_type.value}! (部分匹配)")
                    break
                # 襟翼匹配
                elif "flap" in expected_value.lower() and "flap" in cs_value.lower():
                    matched.append(expected_type)
                    print(f"\n  ✅ 找到 {cs.component_type.value}! (部分匹配)")
                    break
            else:
                print(f"\n  ❌ 未找到 {expected_type.value}")

    return len(matched), len(expected_types)


def main():
    """主测试函数"""
    print("=" * 70)
    print("🔧 增强的控制面检测器测试")
    print("=" * 70)

    results = []

    # 测试 1: 机翼 + 缝翼
    matched, total = test_detector(
        "机翼 + 缝翼",
        create_test_wing_with_slat(),
        [AircraftComponentType.SLAT_LE]
    )
    results.append(("缝翼", matched, total))

    # 测试 2: 机翼 + 扰流板
    matched, total = test_detector(
        "机翼 + 扰流板",
        create_test_wing_with_spoiler(),
        [AircraftComponentType.SPOILER]
    )
    results.append(("扰流板", matched, total))

    # 测试 3: 机翼 + 襟翼
    matched, total = test_detector(
        "机翼 + 襟翼",
        create_test_wing_with_flap(),
        [AircraftComponentType.FLAP_TE]
    )
    results.append(("襟翼", matched, total))

    # 总结
    print("\n" + "=" * 70)
    print("📊 测试总结")
    print("=" * 70)

    total_matched = sum(m for _, m, _ in results)
    total_tests = sum(t for _, _, t in results)

    for name, matched, total in results:
        status = "✅" if matched == total else "⚠️" if matched > 0 else "❌"
        print(f"  {status} {name}: {matched}/{total}")

    print(f"\n总体: {total_matched}/{total_tests} ({total_matched/total_tests*100:.1f}%)")

    return results


if __name__ == "__main__":
    main()
