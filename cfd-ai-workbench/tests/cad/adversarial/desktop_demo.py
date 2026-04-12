#!/usr/bin/env python3
"""
CAD 处理演示 - 桌面版 3D 查看器

使用 matplotlib 3D 显示 CAD 模型的修复前后对比。
"""

import sys
import os
from pathlib import Path
from datetime import datetime

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))


def read_stl_mesh(stl_path):
    """读取 STL 文件并返回顶点和面片"""
    import struct

    with open(stl_path, 'rb') as f:
        # 检查是否是二进制 STL
        header = f.read(80)
        num_triangles = struct.unpack('<I', f.read(4))[0]

        vertices = []
        faces = []

        for _ in range(num_triangles):
            # 法向量 (12字节)
            normal = struct.unpack('<3f', f.read(12))

            # 三个顶点 (36字节)
            v1 = struct.unpack('<3f', f.read(12))
            v2 = struct.unpack('<3f', f.read(12))
            v3 = struct.unpack('<3f', f.read(12))

            # 属性字节计数 (2字节)
            f.read(2)

            vertices.extend([v1, v2, v3])
            faces.append(len(vertices) - 3)
            faces.append(len(vertices) - 2)
            faces.append(len(vertices) - 1)

        import numpy as np
        return np.array(vertices), np.array(faces)


def plot_stl_model(ax, vertices, faces, title, color, offset_x):
    """在指定的轴上绘制 STL 模型"""
    import numpy as np
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    # 应用偏移
    vertices = vertices.copy()
    vertices[:, 0] += offset_x

    # 创建面片集合 (采样显示以提高性能)
    face_collection = []
    step = 1  # 每个面都显示
    for i in range(0, len(faces), 3 * step):
        if i + 2 < len(faces):
            v1 = vertices[faces[i]]
            v2 = vertices[faces[i + 1]]
            v3 = vertices[faces[i + 2]]
            face_collection.append([v1, v2, v3])

    # 添加面片
    mesh = Poly3DCollection(face_collection, alpha=0.85)
    mesh.set_facecolor(color)
    mesh.set_edgecolor('black')
    mesh.set_linewidth(0.05)
    ax.add_collection3d(mesh)

    # 计算边界
    min_x, max_x = vertices[:, 0].min(), vertices[:, 0].max()
    min_y, max_y = vertices[:, 1].min(), vertices[:, 1].max()
    min_z, max_z = vertices[:, 2].min(), vertices[:, 2].max()

    # 设置坐标轴范围
    margin = 3
    ax.set_xlim(min_x - margin, max_x + margin)
    ax.set_ylim(min_y - margin, max_y + margin)
    ax.set_zlim(min_z - margin, max_z + margin)

    # 设置视角
    ax.view_init(elev=20, azim=45)

    # 设置标题 (使用英文避免字体问题)
    ax.set_title(title, color=color, fontsize=18, fontweight='bold', pad=20)

    # 设置背景
    ax.set_facecolor('#2a2a3e')
    ax.grid(True, alpha=0.3, linestyle='--')

    # 坐标轴标签
    ax.set_xlabel('X Axis', color='white', fontsize=12)
    ax.set_ylabel('Y Axis', color='white', fontsize=12)
    ax.set_zlabel('Z Axis', color='white', fontsize=12)

    # 标签颜色
    ax.tick_params(axis='x', colors='white', labelsize=9)
    ax.tick_params(axis='y', colors='white', labelsize=9)
    ax.tick_params(axis='z', colors='white', labelsize=9)
    ax.xaxis.label.set_color('white')
    ax.yaxis.label.set_color('white')
    ax.zaxis.label.set_color('white')


def show_models_with_matplotlib(stl_before_path, stl_after_path):
    """使用 matplotlib 3D 显示模型"""
    import numpy as np
    import matplotlib
    matplotlib.use('MacOSX')  # 使用 macOS 原生后端
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d import Axes3D

    print("\n启动 3D 查看器...")

    try:
        # 加载 STL 文件
        print(f"  加载: {Path(stl_before_path).name}")
        vertices_before, faces_before = read_stl_mesh(stl_before_path)

        print(f"  加载: {Path(stl_after_path).name}")
        vertices_after, faces_after = read_stl_mesh(stl_after_path)

        print(f"    Before: {len(vertices_before)} vertices, {len(faces_before)//3} triangles")
        print(f"    After:  {len(vertices_after)} vertices, {len(faces_after)//3} triangles")

        # 创建图形
        fig = plt.figure(figsize=(18, 9))
        fig.patch.set_facecolor('#1a1a2e')

        # 创建子图
        ax1 = fig.add_subplot(121, projection='3d')
        ax2 = fig.add_subplot(122, projection='3d')

        # 设置修复前模型
        plot_stl_model(ax1, vertices_before, faces_before, "BEFORE: With Defects", "#e74c3c", 0)

        # 设置修复后模型
        plot_stl_model(ax2, vertices_after, faces_after, "AFTER: Fixed Geometry", "#2ecc71", 0)

        # 添加总标题
        fig.suptitle('CAD Model Repair - Before & After Comparison',
                    color='white', fontsize=22, fontweight='bold', y=0.98)

        # 添加说明文字
        fig.text(0.5, 0.02,
                'Left Mouse: Rotate | Right Mouse: Zoom | Close window to exit',
                ha='center', color='#aaaaaa', fontsize=12)

        plt.tight_layout(rect=[0, 0.05, 1, 0.95])

        print("\n✓ 3D Viewer launched!")
        print("\nControls:")
        print("  • Left mouse drag: Rotate")
        print("  • Right mouse drag: Zoom")
        print("  • Close window to exit")
        print()
        print("Model Details:")
        print("  • LEFT (RED): Before repair - contains self-intersection defects")
        print("  • RIGHT (GREEN): After repair - clean geometry")
        print()
        print("Statistics:")
        print(f"  • Triangle count reduced: {len(faces_before)//3} → {len(faces_after)//3}")
        print(f"  • Reduction: {100 * (1 - len(faces_after)/len(faces_before)):.1f}%")
        print()

        plt.show()

        return True

    except Exception as e:
        print(f"\n✗ 3D display failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """主函数"""
    print("=" * 80)
    print(" " * 15 + "CAD Processing Demo - 3D Viewer")
    print("=" * 80)
    print()

    # 检查 matplotlib
    try:
        import matplotlib
        print(f"✓ Matplotlib {matplotlib.__version__} installed")
    except ImportError:
        print("Installing Matplotlib...")
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "matplotlib", "-q"],
                       check=True)
        print("✓ Matplotlib installed")

    print()

    # 使用已生成的 STL 文件
    stl_output_dir = Path(__file__).parent.parent.parent.parent / "stl_output"
    stl_before = stl_output_dir / "before_defect.stl"
    stl_after = stl_output_dir / "after_fixed.stl"

    if not stl_before.exists() or not stl_after.exists():
        print(f"✗ STL files not found: {stl_output_dir}")
        return

    print(f"[1/2] STL files: {stl_output_dir}")
    print("-" * 80)
    print(f"  • {stl_before.name} ({stl_before.stat().st_size / 1024:.1f} KB)")
    print(f"  • {stl_after.name} ({stl_after.stat().st_size / 1024:.1f} KB)")

    # 显示模型
    print()
    print("[2/2] Launching 3D Viewer...")
    print("-" * 80)

    success = show_models_with_matplotlib(str(stl_before), str(stl_after))

    print()
    print("=" * 80)
    print("Demo Complete!")
    print("=" * 80)

    if success:
        print("\n✓ 3D Viewer is running")
        print("  You should see:")
        print("    • LEFT (RED): Before repair (with defects)")
        print("    • RIGHT (GREEN): After repair (clean)")
    else:
        print("\n⚠ Viewer launch failed")

    print("=" * 80)


if __name__ == "__main__":
    main()
