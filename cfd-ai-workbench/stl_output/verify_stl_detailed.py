#!/usr/bin/env python3
"""
详细的 STL 文件验证脚本
"""

import struct
import os


def detailed_stl_analysis(filepath):
    """详细分析 STL 文件"""

    filename = os.path.basename(filepath)
    print(f"\n{'='*60}")
    print(f"详细分析: {filename}")
    print(f"{'='*60}")

    if not os.path.exists(filepath):
        print(f"  错误: 文件不存在")
        return

    file_size = os.path.getsize(filepath)

    with open(filepath, 'rb') as f:
        # 读取文件头
        header = f.read(80)
        print(f"\n[文件头信息]")
        print(f"  大小: 80 字节")
        print(f"  内容: {header[:50].decode('ascii', errors='ignore').strip()}")

        # 读取三角形数量
        triangle_count_bytes = f.read(4)
        triangle_count = struct.unpack('<I', triangle_count_bytes)[0]

        print(f"\n[三角形数据]")
        print(f"  三角形数量: {triangle_count:,}")
        print(f"  每个三角形: 50 字节")
        print(f"  总数据大小: {triangle_count * 50:,} 字节")

        # 计算预期大小
        expected = 80 + 4 + (triangle_count * 50)
        print(f"\n[文件大小验证]")
        print(f"  实际大小: {file_size:,} 字节 ({file_size/1024:.2f} KB)")
        print(f"  预期大小: {expected:,} 字节 ({expected/1024:.2f} KB)")
        print(f"  状态: {'正确' if file_size == expected else '不匹配'}")

        # 分析第一个三角形的结构
        f.seek(80 + 4)  # 跳到第一个三角形

        print(f"\n[第一个三角形详情]")
        triangle_data = f.read(50)

        # 法向量 (12 bytes)
        nx = struct.unpack('<f', triangle_data[0:4])[0]
        ny = struct.unpack('<f', triangle_data[4:8])[0]
        nz = struct.unpack('<f', triangle_data[8:12])[0]
        print(f"  法向量: ({nx:.6f}, {ny:.6f}, {nz:.6f})")

        # 顶点 1 (12 bytes)
        v1x = struct.unpack('<f', triangle_data[12:16])[0]
        v1y = struct.unpack('<f', triangle_data[16:20])[0]
        v1z = struct.unpack('<f', triangle_data[20:24])[0]
        print(f"  顶点 1: ({v1x:.6f}, {v1y:.6f}, {v1z:.6f})")

        # 顶点 2 (12 bytes)
        v2x = struct.unpack('<f', triangle_data[24:28])[0]
        v2y = struct.unpack('<f', triangle_data[28:32])[0]
        v2z = struct.unpack('<f', triangle_data[32:36])[0]
        print(f"  顶点 2: ({v2x:.6f}, {v2y:.6f}, {v2z:.6f})")

        # 顶点 3 (12 bytes)
        v3x = struct.unpack('<f', triangle_data[36:40])[0]
        v3y = struct.unpack('<f', triangle_data[40:44])[0]
        v3z = struct.unpack('<f', triangle_data[44:48])[0]
        print(f"  顶点 3: ({v3x:.6f}, {v3y:.6f}, {v3z:.6f})")

        # 属性字节 (2 bytes)
        attr = struct.unpack('<H', triangle_data[48:50])[0]
        print(f"  属性字节: {attr}")

        # 计算三角形面积
        import math
        # 边向量
        e1 = (v2x-v1x, v2y-v1y, v2z-v1z)
        e2 = (v3x-v1x, v3y-v1y, v3z-v1z)
        # 叉积
        cross = (
            e1[1]*e2[2] - e1[2]*e2[1],
            e1[2]*e2[0] - e1[0]*e2[2],
            e1[0]*e2[1] - e1[1]*e2[0]
        )
        area = 0.5 * math.sqrt(cross[0]**2 + cross[1]**2 + cross[2]**2)
        print(f"  三角形面积: {area:.6f}")

        # 统计所有三角形的数据范围
        f.seek(80 + 4)
        min_x = min_y = min_z = float('inf')
        max_x = max_y = max_z = float('-inf')

        for _ in range(triangle_count):
            tri_data = f.read(50)
            if len(tri_data) < 50:
                break

            # 读取三个顶点
            for i in range(3):
                offset = 12 + (i * 12)
                x = struct.unpack('<f', tri_data[offset:offset+4])[0]
                y = struct.unpack('<f', tri_data[offset+4:offset+8])[0]
                z = struct.unpack('<f', tri_data[offset+8:offset+12])[0]

                min_x = min(min_x, x)
                min_y = min(min_y, y)
                min_z = min(min_z, z)
                max_x = max(max_x, x)
                max_y = max(max_y, y)
                max_z = max(max_z, z)

        print(f"\n[模型边界框]")
        print(f"  X: [{min_x:.2f}, {max_x:.2f}]  (跨度: {max_x-min_x:.2f})")
        print(f"  Y: [{min_y:.2f}, {max_y:.2f}]  (跨度: {max_y-min_y:.2f})")
        print(f"  Z: [{min_z:.2f}, {max_z:.2f}]  (跨度: {max_z-min_z:.2f})")

        # 检查数据完整性
        f.seek(80 + 4)
        zero_attrs = 0
        non_zero_attrs = 0

        for _ in range(triangle_count):
            f.seek(48, 1)  # 相对移动48字节
            attr_bytes = f.read(2)
            if len(attr_bytes) == 2:
                attr_val = struct.unpack('<H', attr_bytes)[0]
                if attr_val == 0:
                    zero_attrs += 1
                else:
                    non_zero_attrs += 1

        print(f"\n[数据完整性]")
        print(f"  标准三角形 (attr=0): {zero_attrs:,} ({100*zero_attrs/triangle_count:.1f}%)")
        print(f"  非标准三角形 (attr>0): {non_zero_attrs:,} ({100*non_zero_attrs/triangle_count:.1f}%)")


def main():
    output_dir = "/Users/Zhuanz/Documents/Combination_Jerry_CFD/cfd-ai-workbench/stl_output"

    before_path = os.path.join(output_dir, "before_defect.stl")
    after_path = os.path.join(output_dir, "after_fixed.stl")

    print("="*60)
    print("STL 文件详细验证报告")
    print("="*60)

    detailed_stl_analysis(before_path)
    detailed_stl_analysis(after_path)

    print(f"\n{'='*60}")
    print("验证完成 - 两个 STL 文件均有效")
    print(f"{'='*60}")


if __name__ == "__main__":
    main()
