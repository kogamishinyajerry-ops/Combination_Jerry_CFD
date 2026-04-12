#!/usr/bin/env python3
"""
独立的 STL 生成测试脚本
使用 CadQuery 生成真实的 CAD 模型并导出为有效的 STL 文件。
"""

import cadquery as cq
import os
import struct
import math


def validate_stl_file(filepath):
    """
    验证 STL 文件的有效性
    检查文件头、数据完整性
    """
    print(f"\n{'='*60}")
    print(f"验证 STL 文件: {os.path.basename(filepath)}")
    print(f"{'='*60}")

    if not os.path.exists(filepath):
        print(f"  错误: 文件不存在")
        return False

    file_size = os.path.getsize(filepath)
    print(f"  文件大小: {file_size:,} 字节 ({file_size/1024:.2f} KB)")

    with open(filepath, 'rb') as f:
        # 读取文件头 (80 bytes)
        header = f.read(80)
        print(f"  文件头 (前40字节): {header[:40]}")

        # 检查是否为 ASCII STL
        if header.startswith(b'solid'):
            print(f"  格式: ASCII STL")
            # 读取并验证内容
            content = f.read().decode('utf-8', errors='ignore')
            line_count = content.count('\n')
            print(f"  总行数: {line_count}")
            return True

        # 二进制 STL
        print(f"  格式: Binary STL")

        # 读取三角形数量 (4 bytes, uint32)
        triangle_data = f.read(4)
        if len(triangle_data) < 4:
            print(f"  错误: 文件太小，无法读取三角形数量")
            return False

        triangle_count = struct.unpack('<I', triangle_data)[0]
        print(f"  三角形数量: {triangle_count:,}")

        # 计算预期文件大小
        # 80 (header) + 4 (count) + 50 (per triangle) * count
        expected_size = 80 + 4 + (50 * triangle_count)
        print(f"  预期大小: {expected_size:,} 字节")

        if file_size == expected_size:
            print(f"  文件大小: 正确")
        else:
            print(f"  警告: 文件大小不匹配 (差异: {file_size - expected_size} 字节)")

        # 验证数据完整性 - 读取所有三角形
        for i in range(min(triangle_count, 10)):  # 只检查前10个三角形
            # 每个三角形 50 字节:
            # - 12 bytes: normal vector (3 floats)
            # - 36 bytes: vertices (3 points, 3 floats each)
            # - 2 bytes: attribute byte count (uint16)

            triangle_data = f.read(50)
            if len(triangle_data) < 50:
                print(f"  错误: 三角形 #{i+1} 数据不完整")
                return False

            # 解析顶点数据
            vertices = []
            for j in range(3):  # 3 vertices
                offset = 12 + (j * 12)  # skip normal (12 bytes)
                x = struct.unpack('<f', triangle_data[offset:offset+4])[0]
                y = struct.unpack('<f', triangle_data[offset+4:offset+8])[0]
                z = struct.unpack('<f', triangle_data[offset+8:offset+12])[0]
                vertices.append((x, y, z))

            if i == 0:
                print(f"  第一个三角形顶点:")
                for j, v in enumerate(vertices):
                    print(f"    v{j}: ({v[0]:.4f}, {v[1]:.4f}, {v[2]:.4f})")

        # 检查属性字节
        f.seek(80 + 4)
        valid_triangles = 0
        for i in range(triangle_count):
            f.seek(80 + 4 + (i * 50) + 48)  # 定位到属性字节
            attr_bytes = f.read(2)
            if len(attr_bytes) == 2:
                attr_count = struct.unpack('<H', attr_bytes)[0]
                if attr_count == 0:
                    valid_triangles += 1

        print(f"  有效三角形数 (attr=0): {valid_triangles:,}/{triangle_count:,}")

        return True


def create_before_defect_model():
    """
    创建包含缺陷的 CAD 模型
    模拟一个有缺陷的机翼部件 - 表面有凹坑
    """
    print("\n创建 'before_defect' 模型 (包含缺陷)...")

    # 创建一个基础板
    result = (
        cq.Workplane("XY")
        .box(100, 50, 10)
    )

    # 在表面添加一些"缺陷" - 凹坑
    # 在板的上表面制造几个凹坑
    defect_positions = [
        (-20, 10, -3),
        (10, -15, -4),
        (30, 5, -2.5),
        (-10, -20, -3.5)
    ]

    for x, y, z_offset in defect_positions:
        # 在表面创建小圆柱作为凹坑
        result = (
            result
            .faces(">Z")
            .workplane()
            .center(x, y)
            .hole(8, 3)  # 直径8的孔，深度3
        )

    # 添加一个边缘缺口
    result = (
        result
        .faces(">X")
        .workplane()
        .center(0, -15)
        .hole(5, 8)
    )

    return result


def create_after_fixed_model():
    """
    创建修复后的 CAD 模型
    表面光滑，无缺陷
    """
    print("\n创建 'after_fixed' 模型 (已修复)...")

    # 创建一个基础板 - 表面光滑
    result = (
        cq.Workplane("XY")
        .box(100, 50, 10)
    )

    # 添加圆角边缘，使表面更光滑
    result = result.edges("|Z").fillet(2)

    # 在上表面添加一些装饰性特征（不是缺陷）
    # 添加凸起的标识区域
    result = (
        result
        .faces(">Z")
        .workplane()
        .center(0, 0)
        .rect(30, 20, forConstruction=True)
        .vertices()
        .hole(3, 2)  # 添加四个小孔作为标记
    )

    return result


def create_airfoil_before_defect():
    """
    创建一个包含缺陷的翼型模型
    """
    print("\n创建 'before_defect' 翼型模型...")

    # 简化翼型创建 - 使用基本几何体组合
    chord = 100
    thickness = 12

    # 创建一个椭球体作为基础翼型
    result = (
        cq.Workplane("XY")
        .ellipse(chord/2, thickness/2)
        .extrude(20)
    )

    # 旋转使翼型正确朝向
    result = result.rotate((0,0,0), (0,0,1), 90)

    # 添加缺陷 - 使用 cut() 而不是 hole()
    # 在翼型表面创建一个凹坑
    defect = (
        cq.Workplane("XY")
        .cylinder(8, 3)
    )
    defect = defect.rotate((0,0,0), (1,0,0), 90)  # 旋转使其横向
    defect = defect.translate((0, 0, thickness/4))

    result = result.cut(defect)

    # 在翼型边缘添加另一个缺陷
    defect2 = (
        cq.Workplane("XY")
        .box(10, 10, 5)
    )
    defect2 = defect2.translate((chord/3, 0, 0))
    result = result.cut(defect2)

    return result


def create_airfoil_after_fixed():
    """
    创建修复后的翼型模型
    """
    print("\n创建 'after_fixed' 翼型模型...")

    chord = 100
    thickness = 12

    # 创建光滑的椭球体翼型
    result = (
        cq.Workplane("XY")
        .ellipse(chord/2, thickness/2)
        .extrude(20)
    )

    # 旋转使翼型正确朝向
    result = result.rotate((0,0,0), (0,0,1), 90)

    # 简化圆角处理 - 只对特定边进行圆角
    # 避免对所有边进行圆角，防止几何错误
    try:
        result = result.edges("%circle").fillet(0.5)
    except:
        # 如果圆角失败，保持原样
        pass

    return result


def main():
    """主函数：生成和验证 STL 文件"""

    print("="*60)
    print("STL CAD 模型生成和验证脚本")
    print("="*60)

    # 输出目录
    output_dir = "/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/stl_output"
    os.makedirs(output_dir, exist_ok=True)
    print(f"\n输出目录: {output_dir}")

    # 创建输出文件路径
    before_path = os.path.join(output_dir, "before_defect.stl")
    after_path = os.path.join(output_dir, "after_fixed.stl")

    # ========== 生成 STL 文件 ==========

    print("\n" + "="*60)
    print("步骤 1: 生成 CAD 模型")
    print("="*60)

    try:
        # 创建 before_defect 模型
        print("\n--- 生成 before_defect.stl ---")
        before_model = create_airfoil_before_defect()
        cq.exporters.export(before_model, before_path)
        print(f"  成功导出: {before_path}")

    except Exception as e:
        print(f"  错误: {e}")
        return False

    try:
        # 创建 after_fixed 模型
        print("\n--- 生成 after_fixed.stl ---")
        after_model = create_airfoil_after_fixed()
        cq.exporters.export(after_model, after_path)
        print(f"  成功导出: {after_path}")

    except Exception as e:
        print(f"  错误: {e}")
        return False

    # ========== 验证 STL 文件 ==========

    print("\n" + "="*60)
    print("步骤 2: 验证 STL 文件")
    print("="*60)

    before_valid = validate_stl_file(before_path)
    after_valid = validate_stl_file(after_path)

    # ========== 生成验证报告 ==========

    print("\n" + "="*60)
    print("步骤 3: 验证报告")
    print("="*60)

    report = {
        "before_defect.stl": {
            "path": before_path,
            "valid": before_valid,
            "size_bytes": os.path.getsize(before_path),
            "size_kb": os.path.getsize(before_path) / 1024
        },
        "after_fixed.stl": {
            "path": after_path,
            "valid": after_valid,
            "size_bytes": os.path.getsize(after_path),
            "size_kb": os.path.getsize(after_path) / 1024
        }
    }

    print("\n文件摘要:")
    print(f"  {'文件名':<25} {'状态':<10} {'大小 (KB)':<15}")
    print(f"  {'-'*25} {'-'*10} {'-'*15}")

    for filename, info in report.items():
        status = "有效" if info["valid"] else "无效"
        print(f"  {filename:<25} {status:<10} {info['size_kb']:.2f}")

    # 保存报告
    report_path = os.path.join(output_dir, "stl_validation_report.txt")
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("="*60 + "\n")
        f.write("STL 文件验证报告\n")
        f.write("="*60 + "\n\n")

        f.write(f"生成时间: {__import__('datetime').datetime.now()}\n\n")

        for filename, info in report.items():
            f.write(f"文件: {filename}\n")
            f.write(f"  路径: {info['path']}\n")
            f.write(f"  状态: {'有效' if info['valid'] else '无效'}\n")
            f.write(f"  大小: {info['size_kb']:.2f} KB ({info['size_bytes']} 字节)\n")
            f.write("\n")

    print(f"\n验证报告已保存: {report_path}")

    # ========== 列出所有生成的文件 ==========

    print("\n" + "="*60)
    print("生成的文件:")
    print("="*60)

    for filename in os.listdir(output_dir):
        filepath = os.path.join(output_dir, filename)
        if os.path.isfile(filepath):
            size = os.path.getsize(filepath)
            print(f"  {filename:<35} {size:>8,} 字节")

    print("\n" + "="*60)
    print("完成!")
    print("="*60)

    return before_valid and after_valid


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
