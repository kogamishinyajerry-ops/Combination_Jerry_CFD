#!/usr/bin/env python3
"""
CAD 处理完整可视化演示 - 一键运行

生成带瑕疵的 CAD 几何，创建可视化图表，生成带中文支持和完整图像的 PDF 报告。
"""

import sys
import os
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))


def print_banner():
    """打印横幅"""
    print("""
╔═══════════════════════════════════════════════════════════════════════╗
║                                                                       ║
║           CAD 处理可视化演示系统 - 完整版                             ║
║                                                                       ║
║   生成内容：                                                           ║
║   ✓ CAD 几何结构示意图                                                 ║
║   ✓ 问题区域标注图                                                     ║
║   ✓ 质量对比图表                                                       ║
║   ✓ 处理流程图                                                         ║
║   ✓ 中文字体 PDF 报告                                                  ║
║                                                                       ║
╚═══════════════════════════════════════════════════════════════════════╝
    """)


def main():
    """主函数"""
    print_banner()

    # 导入模块
    print("\n[1/3] 运行可视化演示，生成图像...")
    print("-" * 75)

    from tests.cad.adversarial.visual_demo import CADProcessingVisualDemo

    output_dir = Path(__file__).parent / "reports" / "visual_demo"
    output_dir.mkdir(parents=True, exist_ok=True)

    demo = CADProcessingVisualDemo(output_dir=output_dir)
    report = demo.run()

    # 保存报告数据
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = output_dir / f"visual_demo_report_{timestamp}.json"

    import json
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(report.to_dict(), f, indent=2, ensure_ascii=False)

    print(f"\n✓ 报告数据: {json_path}")

    # 列出生成的图像
    print(f"\n✓ 生成图像 ({len(report.images)} 个):")
    for img in report.images:
        print(f"  • {Path(img).name}")

    # 生成 PDF
    print("\n[2/3] 生成增强版 PDF 报告...")
    print("-" * 75)

    from tests.cad.adversarial.enhanced_pdf_report import generate_enhanced_pdf

    try:
        pdf_path = generate_enhanced_pdf(str(json_path))
        print(f"✓ PDF 报告: {pdf_path}")
    except Exception as e:
        print(f"✗ PDF 生成失败: {e}")
        import traceback
        traceback.print_exc()
        return None

    # 打开 PDF
    print("\n[3/3] 打开 PDF 报告...")
    print("-" * 75)

    import subprocess
    try:
        subprocess.run(["open", str(pdf_path)], check=False)
    except:
        pass

    # 显示摘要
    print("\n" + "=" * 75)
    print("演示完成！")
    print("=" * 75)
    print(f"\n挑战类型: {report.challenge_name}")
    print(f"难度级别: {report.challenge_difficulty}")
    print(f"总步骤数: {len(report.steps)}")
    print(f"最终状态: {'成功' if report.final_success else '失败'}")
    print(f"总耗时: {report.total_duration_ms / 1000:.2f} 秒")

    print(f"\n生成的文件:")
    print(f"  JSON: {json_path}")
    print(f"  PDF:  {pdf_path}")
    print(f"  图像: {output_dir / 'images' /'}")

    print("\n" + "=" * 75)
    print("PDF 报告包含:")
    print("  • 第 1 页: 封面 + 关键指标")
    print("  • 第 2 页: CAD 几何结构示意图")
    print("  • 第 3 页: 问题区域标注图")
    print("  • 第 4 页: 执行摘要 + 处理流程表")
    print("  • 第 5 页: 修复前后质量对比图")
    print("  • 第 6 页: 质量详细评分表")
    print("  • 第 7 页: 完整处理流程图")
    print("=" * 75)

    return pdf_path


if __name__ == "__main__":
    try:
        pdf_path = main()
        if pdf_path:
            print(f"\n✓ 演示成功完成！")
            sys.exit(0)
        else:
            print(f"\n⚠ 演示部分完成（PDF 生成失败）")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n\n演示被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n✗ 演示失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
