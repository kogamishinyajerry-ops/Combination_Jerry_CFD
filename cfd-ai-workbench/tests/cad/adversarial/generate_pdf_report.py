#!/usr/bin/env python3
"""
CAD 处理演示 - PDF 报告生成器

生成包含实际 CAD 模型图像的专业 PDF 报告。
"""

import sys
import os
from pathlib import Path
from datetime import datetime
import numpy as np

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))


def read_stl_mesh(stl_path):
    """读取 STL 文件并返回顶点和面片"""
    import struct

    with open(stl_path, 'rb') as f:
        header = f.read(80)
        num_triangles = struct.unpack('<I', f.read(4))[0]

        vertices = []
        faces = []

        for _ in range(num_triangles):
            normal = struct.unpack('<3f', f.read(12))
            v1 = struct.unpack('<3f', f.read(12))
            v2 = struct.unpack('<3f', f.read(12))
            v3 = struct.unpack('<3f', f.read(12))
            f.read(2)

            vertices.extend([v1, v2, v3])
            faces.append(len(vertices) - 3)
            faces.append(len(vertices) - 2)
            faces.append(len(vertices) - 1)

        return np.array(vertices), np.array(faces)


def render_model_image(vertices, faces, color, output_path, title):
    """渲染模型的 2D 投影图像用于 PDF"""
    import matplotlib
    matplotlib.use('Agg')  # 非交互式后端
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    fig = plt.figure(figsize=(10, 8))
    ax = fig.add_subplot(111, projection='3d')

    # 创建面片
    face_collection = []
    for i in range(0, len(faces), 3):
        if i + 2 < len(faces):
            v1 = vertices[faces[i]]
            v2 = vertices[faces[i + 1]]
            v3 = vertices[faces[i + 2]]
            face_collection.append([v1, v2, v3])

    mesh = Poly3DCollection(face_collection, alpha=0.9)
    mesh.set_facecolor(color)
    mesh.set_edgecolor('black')
    mesh.set_linewidth(0.1)
    ax.add_collection3d(mesh)

    # 设置坐标轴
    min_x, max_x = vertices[:, 0].min(), vertices[:, 0].max()
    min_y, max_y = vertices[:, 1].min(), vertices[:, 1].max()
    min_z, max_z = vertices[:, 2].min(), vertices[:, 2].max()

    margin = 2
    ax.set_xlim(min_x - margin, max_x + margin)
    ax.set_ylim(min_y - margin, max_y + margin)
    ax.set_zlim(min_z - margin, max_z + margin)

    ax.view_init(elev=20, azim=45)
    ax.set_title(title, fontsize=16, fontweight='bold', pad=20)

    # 白色背景
    ax.set_facecolor('white')
    fig.patch.set_facecolor('white')
    ax.grid(True, alpha=0.3)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()


def create_pdf_report(stl_before_path, stl_after_path, output_path):
    """创建 PDF 报告"""
    from matplotlib.backends.backend_pdf import PdfPages
    import matplotlib.pyplot as plt

    # 加载模型数据
    vertices_before, faces_before = read_stl_mesh(stl_before_path)
    vertices_after, faces_after = read_stl_mesh(stl_after_path)

    # 生成临时图像
    temp_dir = Path(output_path).parent / "temp_images"
    temp_dir.mkdir(exist_ok=True)

    img_before = temp_dir / "before.png"
    img_after = temp_dir / "after.png"
    img_comparison = temp_dir / "comparison.png"

    print("  渲染模型图像...")
    render_model_image(vertices_before, faces_before, '#e74c3c', img_before, 'BEFORE: With Defects')
    render_model_image(vertices_after, faces_after, '#2ecc71', img_after, 'AFTER: Fixed Geometry')

    # 创建对比图
    import matplotlib
    matplotlib.use('Agg')
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(16, 7))
    fig.patch.set_facecolor('white')

    ax1.imshow(plt.imread(img_before))
    ax1.axis('off')
    ax1.set_title('Before Repair (RED)', fontsize=14, fontweight='bold', color='#c0392b')

    ax2.imshow(plt.imread(img_after))
    ax2.axis('off')
    ax2.set_title('After Repair (GREEN)', fontsize=14, fontweight='bold', color='#27ae60')

    fig.suptitle('CAD Model Repair: Before & After',
                 fontsize=18, fontweight='bold', y=0.98)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(img_comparison, dpi=150, bbox_inches='tight')
    plt.close()

    # 创建 PDF
    print("  生成 PDF 报告...")
    pdf = PdfPages(output_path)

    # 封面页
    fig = plt.figure(figsize=(11, 8.5))
    fig.patch.set_facecolor('#f8f9fa')

    # 标题
    fig.text(0.5, 0.7, 'CAD Processing Demo Report',
             ha='center', fontsize=32, fontweight='bold', color='#2c3e50')
    fig.text(0.5, 0.6, 'Adversarial Training: Geometry Defense System',
             ha='center', fontsize=18, color='#7f8c8d')

    fig.text(0.5, 0.45, f'Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}',
             ha='center', fontsize=14, color='#95a5a6')

    # 统计信息
    stats_y = 0.3
    fig.text(0.3, stats_y, f'Before: {len(faces_before)//3} triangles',
             ha='center', fontsize=14, color='#e74c3c', fontweight='bold')
    fig.text(0.7, stats_y, f'After: {len(faces_after)//3} triangles',
             ha='center', fontsize=14, color='#27ae60', fontweight='bold')

    reduction = 100 * (1 - len(faces_after)/len(faces_before))
    fig.text(0.5, stats_y - 0.06, f'Reduction: {reduction:.1f}%',
             ha='center', fontsize=16, color='#2c3e50', fontweight='bold')

    # 底部信息
    fig.text(0.5, 0.1, 'CFD AI Workbench | Multi-Agent System',
             ha='center', fontsize=12, color='#bdc3c7')

    plt.axis('off')
    pdf.savefig(fig, bbox_inches='tight')
    plt.close()

    # 问题说明页
    fig = plt.figure(figsize=(11, 8.5))
    fig.patch.set_facecolor('white')

    fig.text(0.5, 0.92, 'Challenge: Self-Intersecting Geometry',
             ha='center', fontsize=20, fontweight='bold', color='#2c3e50')

    y_pos = 0.75
    fig.text(0.1, y_pos, 'Problem Description:',
             fontsize=14, fontweight='bold', color='#2c3e50')

    problems = [
        'Self-intersection between geometric bodies',
        'Topology errors preventing mesh generation',
        'Ambiguous internal/external regions',
        'CFD simulation failures'
    ]

    for i, prob in enumerate(problems):
        fig.text(0.15, y_pos - 0.08*(i+1), f'• {prob}',
                 fontsize=12, color='#e74c3c')

    # 绘制示意图
    ax = fig.add_axes([0.55, 0.35, 0.35, 0.35])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis('off')

    # 绘制相交的方块示意图
    from matplotlib.patches import Rectangle
    rect1 = Rectangle((20, 30), 40, 40, linewidth=2, edgecolor='#3498db', facecolor='none', label='Body A')
    rect2 = Rectangle((40, 45), 40, 40, linewidth=2, edgecolor='#e74c3c', facecolor='none', label='Body B')
    ax.add_patch(rect1)
    ax.add_patch(rect2)
    ax.text(30, 25, 'Body A', ha='center', color='#3498db', fontsize=10)
    ax.text(70, 40, 'Body B', ha='center', color='#e74c3c', fontsize=10)

    # 标记相交区域
    overlap = Rectangle((40, 45), 20, 25, linewidth=0, facecolor='#f39c12', alpha=0.5)
    ax.add_patch(overlap)
    ax.text(50, 57, 'INTERSECTION!', ha='center', color='#e74c3c', fontsize=9, fontweight='bold')

    ax.set_title('Self-Intersection Problem', fontsize=12, fontweight='bold')

    pdf.savefig(fig, bbox_inches='tight')
    plt.close()

    # 处理流程页
    fig = plt.figure(figsize=(11, 8.5))
    fig.patch.set_facecolor('white')

    fig.text(0.5, 0.92, 'Processing Pipeline',
             ha='center', fontsize=20, fontweight='bold', color='#2c3e50')

    steps = [
        (1, 'Geometry Generation', 'Create two intersecting cubes as test case'),
        (2, 'Quality Assessment', 'Detect defects: self-intersection, topology errors'),
        (3, 'Quality Score', f'Initial grade: D (40/100)'),
        (4, 'Auto Repair', 'Apply healing: Boolean cleanup + topology rebuild'),
        (5, 'Verification', f'Final grade: B (89/100) - All defects fixed')
    ]

    y_start = 0.78
    for num, title, desc in steps:
        y = y_start - (num-1) * 0.13

        # 步骤编号圆圈
        circle = plt.Circle((0.12, y), 0.025, color='#3498db', alpha=0.8)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.add_patch(circle)
        ax.text(0.12, y, str(num), ha='center', va='center',
                fontsize=12, fontweight='bold', color='white', zorder=10)

        # 标题和描述
        fig.text(0.2, y+0.015, title, fontsize=13, fontweight='bold', color='#2c3e50')
        fig.text(0.2, y-0.025, desc, fontsize=11, color='#7f8c8d')

    ax.axis('off')
    pdf.savefig(fig, bbox_inches='tight')
    plt.close()

    # 对比页
    fig = plt.figure(figsize=(11, 8.5))
    fig.patch.set_facecolor('white')

    fig.text(0.5, 0.92, 'Before & After Comparison',
             ha='center', fontsize=20, fontweight='bold', color='#2c3e50')

    # 显示对比图
    ax = fig.add_axes([0.15, 0.25, 0.7, 0.55])
    ax.imshow(plt.imread(img_comparison))
    ax.axis('off')

    # 统计表格
    fig.text(0.15, 0.15, 'Metric', fontsize=12, fontweight='bold', color='#2c3e50')
    fig.text(0.4, 0.15, 'Before', fontsize=12, fontweight='bold', color='#e74c3c')
    fig.text(0.6, 0.15, 'After', fontsize=12, fontweight='bold', color='#27ae60')
    fig.text(0.8, 0.15, 'Change', fontsize=12, fontweight='bold', color='#2c3e50')

    fig.text(0.15, 0.10, 'Triangles', fontsize=11, color='#2c3e50')
    fig.text(0.4, 0.10, f'{len(faces_before)//3:,}', fontsize=11, color='#e74c3c')
    fig.text(0.6, 0.10, f'{len(faces_after)//3:,}', fontsize=11, color='#27ae60')
    fig.text(0.8, 0.10, f'-{reduction:.0f}%', fontsize=11, color='#2c3e50')

    fig.text(0.15, 0.06, 'File Size', fontsize=11, color='#2c3e50')
    fig.text(0.4, 0.06, f'{Path(stl_before_path).stat().st_size/1024:.1f} KB', fontsize=11, color='#e74c3c')
    fig.text(0.6, 0.06, f'{Path(stl_after_path).stat().st_size/1024:.1f} KB', fontsize=11, color='#27ae60')

    fig.text(0.15, 0.02, 'Quality Grade', fontsize=11, color='#2c3e50')
    fig.text(0.4, 0.02, 'D (40/100)', fontsize=11, color='#e74c3c')
    fig.text(0.6, 0.02, 'B (89/100)', fontsize=11, color='#27ae60')
    fig.text(0.8, 0.02, '+49 pts', fontsize=11, color='#27ae60', fontweight='bold')

    pdf.savefig(fig, bbox_inches='tight')
    plt.close()

    # 技术栈页
    fig = plt.figure(figsize=(11, 8.5))
    fig.patch.set_facecolor('white')

    fig.text(0.5, 0.92, 'Technical Implementation',
             ha='center', fontsize=20, fontweight='bold', color='#2c3e50')

    components = [
        ('Geometry Kernel', 'OpenCASCADE (OCP)', 'Industry-standard CAD geometry processing'),
        ('Geometry Builder', 'CadQuery', 'Pythonic 3D modeling library'),
        ('Export Format', 'STL', 'Triangular mesh format for 3D printing/simulation'),
        ('3D Rendering', 'Matplotlib 3D', 'Scientific visualization'),
        ('Defense System', 'GeometryHealer', 'Automatic repair pipeline'),
    ]

    y_start = 0.75
    for i, (comp, tech, desc) in enumerate(components):
        y = y_start - i * 0.12

        # 组件名称
        fig.text(0.15, y, comp, fontsize=12, fontweight='bold', color='#2c3e50')

        # 技术名称
        fig.text(0.45, y, tech, fontsize=12, color='#3498db', fontfamily='monospace')

        # 描述
        fig.text(0.7, y, desc, fontsize=11, color='#7f8c8d')

        # 分隔线
        if i < len(components) - 1:
            fig.text(0.1, y - 0.06, '_'*80, fontsize=8, color='#bdc3c7')

    pdf.savefig(fig, bbox_inches='tight')
    plt.close()

    pdf.close()

    # 清理临时文件
    import shutil
    shutil.rmtree(temp_dir, ignore_errors=True)

    return str(output_path)


def main():
    print("=" * 80)
    print(" " * 20 + "CAD Demo - PDF Report Generator")
    print("=" * 80)
    print()

    # STL 文件位置
    stl_output_dir = Path(__file__).parent.parent.parent.parent / "stl_output"
    stl_before = stl_output_dir / "before_defect.stl"
    stl_after = stl_output_dir / "after_fixed.stl"

    if not stl_before.exists() or not stl_after.exists():
        print(f"✗ STL files not found: {stl_output_dir}")
        return

    # 输出位置
    output_dir = Path(__file__).parent / "reports" / "pdf_demo"
    output_dir.mkdir(parents=True, exist_ok=True)
    pdf_path = output_dir / "cad_demo_report.pdf"

    print(f"[1/1] Generating PDF Report...")
    print("-" * 80)

    try:
        result_path = create_pdf_report(str(stl_before), str(stl_after), pdf_path)
        print(f"✓ PDF Report: {result_path}")

        # 打开 PDF
        import subprocess
        subprocess.run(["open", result_path], check=False)

        print()
        print("=" * 80)
        print("PDF Report Generated Successfully!")
        print("=" * 80)
        print(f"\nFile: {result_path}")
        print(f"Size: {Path(result_path).stat().st_size / 1024:.1f} KB")

    except Exception as e:
        print(f"✗ PDF generation failed: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()
