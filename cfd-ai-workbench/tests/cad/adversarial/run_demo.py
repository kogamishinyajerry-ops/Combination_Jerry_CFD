#!/usr/bin/env python3
"""
CAD 处理完整演示脚本

生成带瑕疵的 CAD 几何，展示完整处理流程，并生成可视化 PDF 报告。
"""

import sys
import os
from pathlib import Path

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))


def print_banner():
    """打印横幅"""
    banner = """
╔═══════════════════════════════════════════════════════════════════════╗
║                                                                       ║
║           CAD 处理演示系统 - 带瑕疵几何修复展示                        ║
║                                                                       ║
║   展示完整的 CAD 处理流程：                                           ║
║   1. 挑战选择 - 选择复杂带瑕疵的 CAD 几何                            ║
║   2. 几何生成 - 生成测试用例                                          ║
║   3. 诊断分析 - 检测几何问题                                          ║
║   4. 质量评估 - 评估初始质量                                          ║
║   5. 防御应用 - 应用修复策略                                          ║
║   6. 结果验证 - 验证修复效果                                          ║
║   7. 报告生成 - 生成 PDF 报告                                         ║
║                                                                       ║
╚═══════════════════════════════════════════════════════════════════════╝
    """
    print(banner)


def main():
    """主函数"""
    print_banner()

    # 导入模块
    print("\n[1/4] 导入模块...")
    from tests.cad.adversarial.demo import CADProcessingDemo, save_json_report
    from tests.cad.adversarial.pdf_report import generate_pdf_report

    # 创建输出目录
    output_dir = Path(__file__).parent / "reports" / "demo"
    output_dir.mkdir(parents=True, exist_ok=True)

    # 运行演示
    print("\n[2/4] 运行 CAD 处理演示...")
    print("=" * 75)
    demo = CADProcessingDemo(output_dir=output_dir)
    report = demo.run()

    # 保存 JSON 报告
    print("\n[3/4] 保存报告数据...")
    from datetime import datetime
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    json_path = output_dir / f"demo_report_{timestamp}.json"
    save_json_report(report, json_path)
    print(f"✓ JSON 报告: {json_path}")

    # 生成 PDF 报告
    print("\n[4/4] 生成 PDF 报告...")
    try:
        pdf_path = generate_pdf_report(str(json_path))
        print(f"✓ PDF 报告: {pdf_path}")

        # 显示摘要
        print("\n" + "=" * 75)
        print("演示完成！处理摘要:")
        print("=" * 75)
        print(f"  挑战类型: {report.challenge_name}")
        print(f"  难度级别: {report.challenge_difficulty}")
        print(f"  总步骤数: {len(report.steps)}")
        print(f"  成功状态: {'成功' if report.final_success else '失败'}")
        print(f"  总耗时: {report.total_duration_ms / 1000:.2f} 秒")
        print("=" * 75)
        print(f"\n报告位置:")
        print(f"  JSON: {json_path}")
        print(f"  PDF:  {pdf_path}")

        return pdf_path

    except Exception as e:
        print(f"✗ PDF 生成失败: {e}")
        print(f"\nJSON 报告仍可用: {json_path}")
        import traceback
        traceback.print_exc()
        return None


if __name__ == "__main__":
    pdf_path = main()
    sys.exit(0 if pdf_path else 1)
