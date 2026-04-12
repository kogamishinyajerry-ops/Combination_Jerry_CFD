"""
对抗式训练执行脚本

运行挑战-防御循环，持续改进 CAD 处理能力。
"""

import sys
import time
import json
from pathlib import Path
from datetime import datetime

# 添加项目路径
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from tests.cad.adversarial.test_cases import (
    ChallengeDifficulty,
    ChallengeCategory,
    get_adversarial_generator,
    create_challenge_suite,
    get_all_challenges,
)
from tests.cad.adversarial.training import (
    TrainingConfig,
    TrainingMetrics,
    AdversarialTraining,
    run_adversarial_training,
    create_training_suite,
)
from services.cad.adversarial.defenses import (
    create_robust_processor,
    heal_geometry,
    DefenseResult,
)


def print_separator(char="=", length=80):
    """打印分隔线"""
    print(char * length)


def print_round_header(round_num, total_rounds):
    """打印训练轮次标题"""
    print_separator()
    print(f"  训练轮次: {round_num}/{total_rounds}")
    print(f"  时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print_separator()


def run_single_round(round_num: int) -> dict:
    """运行单轮训练"""
    results = {
        "round": round_num,
        "challenges_tested": 0,
        "challenges_passed": 0,
        "challenges_failed": 0,
        "details": [],
        "start_time": time.time(),
    }

    # 获取挑战生成器
    generator = get_adversarial_generator()
    challenges = get_all_challenges()

    print(f"\n获取到 {len(challenges)} 个挑战类型")

    # 创建鲁棒处理器
    processor = create_robust_processor()

    # 测试每个挑战
    for challenge in challenges:
        results["challenges_tested"] += 1
        print(f"\n{'='*60}")
        print(f"挑战 #{results['challenges_tested']}: {challenge.name}")
        print(f"难度: {challenge.difficulty.value}")
        print(f"描述: {challenge.description}")
        print(f"{'='*60}")

        try:
            # 生成挑战
            print(f"  正在生成挑战几何...")
            challenge_data = generator.generate_challenge(challenge.name)

            if challenge_data is None:
                print(f"  ⚠ 挑战生成失败（可能需要 CadQuery）")
                results["details"].append({
                    "challenge": challenge.name,
                    "status": "skip",
                    "reason": "generation_failed"
                })
                continue

            print(f"  ✓ 挑战生成成功")

            # 尝试防御
            print(f"  正在应用防御机制...")
            defense_result = processor.process_challenge({
                "name": challenge.name,
                "description": challenge.description,
                "shape": challenge_data.get("shape"),
                "shapes": challenge_data.get("shapes"),
            })

            # 记录结果
            detail = {
                "challenge": challenge.name,
                "difficulty": challenge.difficulty.value,
                "status": "passed" if defense_result.success else "failed",
                "processing_time": defense_result.processing_time,
                "actions_taken": defense_result.actions_taken,
                "remaining_issues": defense_result.remaining_issues,
            }

            if defense_result.success:
                results["challenges_passed"] += 1
                print(f"  ✓ 防御成功")
                print(f"    处理时间: {defense_result.processing_time:.3f}s")
                print(f"    执行动作: {', '.join(defense_result.actions_taken)}")
            else:
                results["challenges_failed"] += 1
                print(f"  ✗ 防御失败")
                print(f"    剩余问题: {', '.join(defense_result.remaining_issues)}")

            results["details"].append(detail)

        except Exception as e:
            results["challenges_failed"] += 1
            print(f"  ✗ 异常: {str(e)[:100]}")
            results["details"].append({
                "challenge": challenge.name,
                "status": "error",
                "error": str(e)[:200],
            })

    results["end_time"] = time.time()
    results["duration"] = results["end_time"] - results["start_time"]
    results["success_rate"] = (
        results["challenges_passed"] / results["challenges_tested"] * 100
        if results["challenges_tested"] > 0
        else 0
    )

    return results


def print_round_summary(results: dict):
    """打印轮次总结"""
    print_separator()
    print("  训练轮次总结")
    print_separator()
    print(f"  测试挑战数: {results['challenges_tested']}")
    print(f"  通过数量:   {results['challenges_passed']}")
    print(f"  失败数量:   {results['challenges_failed']}")
    print(f"  成功率:     {results['success_rate']:.1f}%")
    print(f"  总耗时:     {results['duration']:.2f}s")
    print_separator()

    # 显示失败的挑战
    failed = [d for d in results["details"] if d.get("status") == "failed"]
    if failed:
        print("\n  需要改进的防御机制:")
        for detail in failed:
            print(f"    - {detail['challenge']}: {detail.get('remaining_issues', ['未知问题'])}")
        print()


def save_training_report(results: dict, round_num: int):
    """保存训练报告"""
    report_dir = Path(__file__).parent / "reports"
    report_dir.mkdir(exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_file = report_dir / f"round_{round_num:03d}_{timestamp}.json"

    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"  训练报告已保存: {report_file}")


def main():
    """主函数"""
    print_separator()
    print("  CAD 对抗式训练系统")
    print("  Adversarial Training for CAD Processing")
    print_separator()

    # 配置
    max_rounds = 5
    target_success_rate = 80.0

    print(f"\n配置:")
    print(f"  最大训练轮次: {max_rounds}")
    print(f"  目标成功率:   {target_success_rate}%")

    overall_results = {
        "start_time": time.time(),
        "rounds": [],
    }

    # 运行多轮训练
    for round_num in range(1, max_rounds + 1):
        print_round_header(round_num, max_rounds)

        # 运行单轮
        round_results = run_single_round(round_num)
        overall_results["rounds"].append(round_results)

        # 打印总结
        print_round_summary(round_results)
        save_training_report(round_results, round_num)

        # 检查是否达到目标
        if round_results["success_rate"] >= target_success_rate:
            print(f"\n  🎉 成功率达到目标 ({round_results['success_rate']:.1f}% >= {target_success_rate}%)")
            print(f"  训练提前完成!")
            break

        # 如果不是最后一轮，显示改进建议
        if round_num < max_rounds:
            print(f"\n  等待 2 秒后继续下一轮...")
            time.sleep(2)

    overall_results["end_time"] = time.time()
    overall_results["total_duration"] = overall_results["end_time"] - overall_results["start_time"]

    # 打印总体总结
    print_separator()
    print("  训练完成 - 总体总结")
    print_separator()

    total_rounds = len(overall_results["rounds"])
    if total_rounds > 0:
        avg_success_rate = sum(
            r["success_rate"] for r in overall_results["rounds"]
        ) / total_rounds
        final_success_rate = overall_results["rounds"][-1]["success_rate"]
        improvement = (
            overall_results["rounds"][-1]["success_rate"] -
            overall_results["rounds"][0]["success_rate"]
        ) if total_rounds > 1 else 0

        print(f"  完成轮次:     {total_rounds}")
        print(f"  总耗时:       {overall_results['total_duration']:.2f}s")
        print(f"  平均成功率:   {avg_success_rate:.1f}%")
        print(f"  最终成功率:   {final_success_rate:.1f}%")
        print(f"  成功率提升:   {improvement:+.1f}%")

    print_separator()

    # 保存总体报告
    report_file = Path(__file__).parent / "reports" / "training_summary.json"
    report_file.parent.mkdir(exist_ok=True)

    with open(report_file, "w", encoding="utf-8") as f:
        json.dump(overall_results, f, indent=2, ensure_ascii=False)

    print(f"\n总体报告已保存: {report_file}")

    return overall_results


if __name__ == "__main__":
    try:
        results = main()
        sys.exit(0)
    except KeyboardInterrupt:
        print("\n\n训练被用户中断")
        sys.exit(1)
    except Exception as e:
        print(f"\n\n训练过程中发生错误: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
