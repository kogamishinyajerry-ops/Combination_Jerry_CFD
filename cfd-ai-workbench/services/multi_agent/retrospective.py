"""
Retrospective - 复盘与改进机制

支持团队复盘、问题分析和改进计划追踪。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class IssueType(Enum):
    """问题类型"""
    QUALITY = "quality"           # 质量问题
    PERFORMANCE = "performance"   # 性能问题
    COMMUNICATION = "communication"  # 沟通问题
    DEPENDENCY = "dependency"     # 依赖问题
    CAPABILITY = "capability"     # 能力不足


class Priority(Enum):
    """优先级"""
    LOW = 1
    MEDIUM = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class Issue:
    """问题记录"""
    issue_id: str
    type: IssueType
    title: str
    description: str
    affected_team: str
    priority: Priority
    status: str = "open"  # open, in_progress, resolved, cancelled

    created_at: datetime = field(default_factory=datetime.now)
    resolved_at: Optional[datetime] = None

    # 影响分析
    impact_score: float = 0.0  # 0-1, 影响程度
    tasks_affected: int = 0  # 影响的任务数


@dataclass
class ActionItem:
    """改进项"""
    action_id: str
    issue_id: str  # 关联的问题
    title: str
    description: str
    assigned_to: str  # 团队 ID
    priority: Priority

    # 目标
    target_metric: str  # 要改进的指标
    current_value: float
    target_value: float

    # 状态
    status: str = "pending"  # pending, in_progress, completed, blocked
    progress: float = 0.0  # 0-1

    created_at: datetime = field(default_factory=datetime.now)
    due_date: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    def update_progress(self, progress: float):
        """更新进度"""
        self.progress = max(0, min(1, progress))
        if self.progress >= 1.0:
            self.status = "completed"
            self.completed_at = datetime.now()


@dataclass
class ImprovementPlan:
    """改进计划"""
    plan_id: str
    iteration: int
    retrospective_date: datetime

    # 数据
    issues: List[Issue] = field(default_factory=list)
    actions: List[ActionItem] = field(default_factory=list)

    # 指标追踪
    baseline_metrics: Dict[str, float] = field(default_factory=dict)
    target_metrics: Dict[str, float] = field(default_factory=dict)
    current_metrics: Dict[str, float] = field(default_factory=dict)

    # 总结
    summary: str = ""
    next_steps: List[str] = field(default_factory=list)

    def get_progress(self) -> float:
        """获取整体进度"""
        if not self.actions:
            return 1.0
        return sum(a.progress for a in self.actions) / len(self.actions)

    def get_status_summary(self) -> Dict[str, Any]:
        """获取状态摘要"""
        return {
            "iteration": self.iteration,
            "issues": len(self.issues),
            "actions": len(self.actions),
            "completed_actions": sum(1 for a in self.actions if a.status == "completed"),
            "progress": f"{self.get_progress():.1%}",
            "due_actions": sum(1 for a in self.actions if a.status != "completed"),
        }


class Retrospective:
    """
    复盘会议

    定期评估团队表现，识别问题，制定改进计划。
    """

    def __init__(self, coordinator_id: str = "RETRO-001"):
        self.coordinator_id = coordinator_id
        self.plans: List[ImprovementPlan] = []
        self.current_iteration = 0

    def conduct_retrospective(
        self,
        coordinator: TaskCoordinator,
        results: Dict[str, TaskResult],
        iteration: int = 1,
    ) -> ImprovementPlan:
        """
        进行复盘

        Args:
            coordinator: 任务协调器
            results: 本轮迭代的所有任务结果
            iteration: 迭代编号

        Returns:
            ImprovementPlan 改进计划
        """
        logger.info(f"[{self.coordinator_id}] 开始复盘会议 - 迭代 {iteration}")
        print("\n" + "=" * 70)
        print(f"🔄 复盘会议 - 迭代 {iteration}")
        print("=" * 70)

        plan = ImprovementPlan(
            plan_id=f"PLAN-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            iteration=iteration,
            retrospective_date=datetime.now(),
        )

        # 分析结果，识别问题
        issues = self._analyze_results(coordinator, results, plan)
        plan.issues = issues

        # 生成改进项
        actions = self._generate_actions(issues, coordinator)
        plan.actions = actions

        # 设定目标
        baseline = self._calculate_baseline_metrics(coordinator)
        plan.baseline_metrics = baseline
        plan.target_metrics = self._calculate_target_metrics(baseline, issues)

        # 生成总结
        plan.summary = self._generate_summary(coordinator, results, plan)
        plan.next_steps = self._generate_next_steps(plan)

        self.plans.append(plan)
        self.current_iteration = iteration

        # 打印复盘报告
        self._print_report(plan)

        return plan

    def _analyze_results(
        self,
        coordinator: TaskCoordinator,
        results: Dict[str, TaskResult],
        plan: ImprovementPlan,
    ) -> List[Issue]:
        """分析结果，识别问题"""
        issues = []

        # 检查失败的任务
        for task_id, result in results.items():
            if not result.success:
                issue = Issue(
                    issue_id=f"ISSUE-{len(issues)}",
                    type=IssueType.QUALITY,
                    title=f"任务失败: {task_id}",
                    description=f"错误: {result.errors}",
                    affected_team=result.team_id,
                    priority=Priority.HIGH if task_id else Priority.MEDIUM,
                )
                issues.append(issue)

        # 检查质量分数
        low_quality_tasks = [
            (tid, r) for tid, r in results.items()
            if r.success and r.quality_score < 0.7
        ]

        if low_quality_tasks:
            issue = Issue(
                issue_id=f"ISSUE-{len(issues)}",
                type=IssueType.QUALITY,
                title="质量分数偏低",
                description=f"{len(low_quality_tasks)} 个任务质量分数 < 70%",
                affected_team="multiple",
                priority=Priority.MEDIUM,
            )
            issues.append(issue)

        # 检查处理时间
        slow_tasks = [
            (tid, r) for tid, r in results.items()
            if r.processing_time > 30  # 30秒
        ]

        if slow_tasks:
            issue = Issue(
                issue_id=f"ISSUE-{len(issues)}",
                type=IssueType.PERFORMANCE,
                title="处理时间过长",
                description=f"{len(slow_tasks)} 个任务处理时间 > 30秒",
                affected_team="multiple",
                priority=Priority.LOW,
            )
            issues.append(issue)

        return issues

    def _generate_actions(
        self,
        issues: List[Issue],
        coordinator: TaskCoordinator,
    ) -> List[ActionItem]:
        """生成改进项"""
        actions = []

        for i, issue in enumerate(issues):
            action = ActionItem(
                action_id=f"ACTION-{i}",
                issue_id=issue.issue_id,
                title=f"解决: {issue.title}",
                description=issue.description,
                assigned_to=issue.affected_team,
                priority=issue.priority,
                target_metric="quality_score",
                current_value=0.7,
                target_value=0.9,
            )
            actions.append(action)

        return actions

    def _calculate_baseline_metrics(self, coordinator: TaskCoordinator) -> Dict[str, float]:
        """计算基准指标"""
        return {
            "success_rate": coordinator.completed_tasks / max(1, coordinator.total_tasks),
            "avg_quality": sum(
                t.metrics.avg_quality_score for t in coordinator.teams.values()
            ) / max(1, len(coordinator.teams)),
            "avg_processing_time": sum(
                t.metrics.avg_processing_time for t in coordinator.teams.values()
            ) / max(1, len(coordinator.teams)),
        }

    def _calculate_target_metrics(
        self,
        baseline: Dict[str, float],
        issues: List[Issue],
    ) -> Dict[str, float]:
        """计算目标指标"""
        # 根据问题严重程度调整目标
        quality_penalty = min(0.2, len(issues) * 0.05)

        return {
            "success_rate": min(1.0, baseline["success_rate"] + 0.1),
            "avg_quality": min(1.0, baseline["avg_quality"] + 0.15 - quality_penalty),
            "avg_processing_time": baseline["avg_processing_time"] * 0.8,
        }

    def _generate_summary(
        self,
        coordinator: TaskCoordinator,
        results: Dict[str, TaskResult],
        plan: ImprovementPlan,
    ) -> str:
        """生成总结"""
        success_rate = coordinator.completed_tasks / max(1, coordinator.total_tasks)

        summary = f"""
本迭代完成情况:
  - 总任务: {coordinator.total_tasks}
  - 成功: {coordinator.completed_tasks}
  - 失败: {coordinator.failed_tasks}
  - 成功率: {success_rate:.1%}

发现的问题:
  - 质量: {len([i for i in plan.issues if i.type == IssueType.QUALITY])}
  - 性能: {len([i for i in plan.issues if i.type == IssueType.PERFORMANCE])}
  - 其他: {len([i for i in plan.issues if i.type not in [IssueType.QUALITY, IssueType.PERFORMANCE]])}

改进项: {len(plan.actions)}
"""
        return summary

    def _generate_next_steps(self, plan: ImprovementPlan) -> List[str]:
        """生成下一步行动"""
        steps = []

        for action in plan.actions:
            if action.status == "pending":
                steps.append(f"- {action.assigned_to}: {action.title}")

        if not steps:
            steps.append("- 所有改进项已完成，准备下一轮测试")

        return steps

    def _print_report(self, plan: ImprovementPlan):
        """打印复盘报告"""
        print("\n📋 复盘报告")
        print("-" * 70)

        # 问题清单
        if plan.issues:
            print("\n发现的问题:")
            for issue in plan.issues:
                print(f"  ⚠️  [{issue.type.value}] {issue.title}")
                print(f"      团队: {issue.affected_team} | 优先级: {issue.priority.name}")
        else:
            print("\n✅ 未发现明显问题")

        # 改进项
        if plan.actions:
            print("\n改进计划:")
            for action in plan.actions:
                print(f"  📌 [{action.assigned_team}] {action.title}")
                print(f"      当前: {action.current_value:.2%} -> 目标: {action.target_value:.2%}")
        else:
            print("\n✅ 无需改进项")

        # 指标对比
        print("\n指标追踪:")
        for metric, baseline in plan.baseline_metrics.items():
            target = plan.target_metrics.get(metric, baseline)
            diff = ((target - baseline) / baseline * 100) if baseline > 0 else 0
            arrow = "↑" if target > baseline else "↓" if target < baseline else "→"
            print(f"  {metric}: {baseline:.2%} {arrow} {target:.2%} ({diff:+.1f}%)")

        print("-" * 70)


class IterationManager:
    """
    迭代管理器

    管理多轮迭代，追踪改进进度。
    """

    def __init__(self, max_iterations: int = 5):
        self.max_iterations = max_iterations
        self.current_iteration = 0
        self.retrospective = Retrospective()

    def run_iteration(
        self,
        coordinator: TaskCoordinator,
        workflow: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """运行一轮迭代"""
        self.current_iteration += 1

        print(f"\n{'=' * 70}")
        print(f"🚀 迭代 {self.current_iteration}/{self.max_iterations}")
        print('=' * 70)

        # 执行工作流
        results = coordinator.run_workflow(workflow)

        # 复盘
        if self.current_iteration > 1 or any(not r.success for r in results.values()):
            plan = self.retrospective.conduct_retrospective(
                coordinator, results, self.current_iteration
            )

            # 检查是否继续
            should_continue = self._should_continue(plan, coordinator)

            return {
                "iteration": self.current_iteration,
                "results": results,
                "plan": plan,
                "should_continue": should_continue,
            }

        return {
            "iteration": self.current_iteration,
            "results": results,
            "should_continue": True,
        }

    def _should_continue(self, plan: ImprovementPlan, coordinator: TaskCoordinator) -> bool:
        """判断是否应该继续迭代"""
        # 达到最大迭代次数
        if self.current_iteration >= self.max_iterations:
            print("\n🎯 达到最大迭代次数")
            return False

        # 所有问题已解决
        open_actions = [a for a in plan.actions if a.status != "completed"]
        if not open_actions:
            print("\n✅ 所有问题已解决，无需继续迭代")
            return False

        # 成功率足够高
        success_rate = coordinator.completed_tasks / max(1, coordinator.total_tasks)
        if success_rate >= 0.95:
            print(f"\n🎉 成功率已达到 {success_rate:.1%}，可以结束迭代")
            return False

        print(f"\n➡️  继续下一轮迭代...")
        return True
