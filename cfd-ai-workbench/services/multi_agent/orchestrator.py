#!/usr/bin/env python3
"""
Multi-Agent Orchestrator - 多 Agent 主程序

演示完整的团队协作、迭代、复盘、优化流程。

工作流:
  1. 任务协调器分发任务
  2. 各团队并行处理
  3. 复盘会议分析问题
  4. 制定改进计划
  5. 下一轮迭代优化

Author: Multi-Agent Framework Team
Date: 2026-03-24
"""

import sys
from pathlib import Path

# Add parent directories to path
current_dir = Path(__file__).parent
sys.path.insert(0, str(current_dir.parent))
sys.path.insert(0, str(current_dir))

from .task_coordinator import (
    TaskCoordinator,
    Task,
    TaskPriority,
)
from .teams import (
    GeometryGeneratorTeam,
    CADRecognizerTeam,
    StructuralAnalystTeam,
    ThermalAnalystTeam,
    AcousticsAnalystTeam,
)
from .retrospective import (
    IterationManager,
    ImprovementPlan,
)


class MultiAgentOrchestrator:
    """
    多 Agent 编排器

    协调各个团队完成完整的 CFD-AI 工作流。
    """

    def __init__(self):
        self.coordinator = TaskCoordinator("MAIN-COORD")
        self.iteration_manager = IterationManager(max_iterations=3)

        # 注册团队
        self._register_teams()

    def _register_teams(self):
        """注册所有团队"""
        print("📋 注册 Agent 团队...")
        print("-" * 70)

        self.coordinator.register_team(GeometryGeneratorTeam("GEO-GEN"))
        self.coordinator.register_team(CADRecognizerTeam("CAD-REC"))
        self.coordinator.register_team(StructuralAnalystTeam("STR-ANA"))
        self.coordinator.register_team(ThermalAnalystTeam("THM-ANA"))
        self.coordinator.register_team(AcousticsAnalystTeam("ACO-ANA"))

        print(f"✓ 已注册 {len(self.coordinator.teams)} 个团队\n")

    def create_workflow(self) -> list:
        """创建工作流步骤"""
        return [
            {
                "id": "geometry",
                "type": "generate_geometry",
                "desc": "生成测试飞机几何",
                "data": {"spec": {}},
                "priority": TaskPriority.HIGH,
            },
            {
                "id": "cad_recognition",
                "type": "recognize_cad",
                "desc": "CAD 组件识别",
                "data": {},  # 将在运行时填充 step 文件路径
                "priority": TaskPriority.HIGH,
                "depends": ["geometry"],
            },
            {
                "id": "structural",
                "type": "analyze_structural",
                "desc": "结构载荷分析",
                "data": {"velocity": 150},
                "priority": TaskPriority.NORMAL,
                "depends": ["geometry"],
            },
            {
                "id": "thermal",
                "type": "analyze_thermal",
                "desc": "气动热分析",
                "data": {"mach_number": 0.78},
                "priority": TaskPriority.NORMAL,
                "depends": ["geometry"],
            },
            {
                "id": "acoustics",
                "type": "analyze_acoustics",
                "desc": "噪声预测分析",
                "data": {"velocity": 150},
                "priority": TaskPriority.NORMAL,
                "depends": ["geometry"],
            },
        ]

    def run(self, max_iterations: int = 3):
        """运行多 Agent 协作"""
        print("\n" + "=" * 70)
        print("🚀 CFD-AI Multi-Agent 协作系统启动")
        print("=" * 70)

        self.iteration_manager.max_iterations = max_iterations

        iteration = 0
        while iteration < max_iterations:
            # 创建工作流
            workflow = self.create_workflow()

            # 运行迭代
            iteration_result = self.iteration_manager.run_iteration(
                self.coordinator, workflow
            )

            iteration = iteration_result["iteration"]

            # 检查是否继续
            if not iteration_result.get("should_continue", True):
                break

        # 最终报告
        self._print_final_report()

    def _print_final_report(self):
        """打印最终报告"""
        print("\n" + "=" * 70)
        print("📊 最终报告")
        print("=" * 70)

        status = self.coordinator.get_status()

        print(f"\n总体统计:")
        print(f"  总任务: {status['total_tasks']}")
        print(f"  成功: {status['completed']}")
        print(f"  失败: {status['failed']}")

        print(f"\n团队表现:")
        for team_id, team_status in status["teams"].items():
            print(f"  {team_id}:")
            print(f"    状态: {team_status['status']}")
            print(f"    能力: {team_status['capabilities']}")
            print(f"    成功率: {team_status['success_rate']}")
            print(f"    平均质量: {team_status['avg_quality']}")

        # 迭代总结
        retro = self.iteration_manager.retrospective
        print(f"\n迭代总结:")
        print(f"  总迭代次数: {retro.current_iteration}")

        if retro.plans:
            latest_plan = retro.plans[-1]
            summary = latest_plan.get_status_summary()
            print(f"  {summary}")


def main():
    """主入口"""
    orchestrator = MultiAgentOrchestrator()
    orchestrator.run(max_iterations=2)


if __name__ == "__main__":
    main()
