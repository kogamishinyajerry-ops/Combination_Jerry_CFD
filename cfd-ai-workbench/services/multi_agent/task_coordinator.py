"""
Task Coordinator - 任务协调器

负责任务分发、进度跟踪、结果汇总。
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .agent_team import AgentTeam, TeamStatus

logger = logging.getLogger(__name__)


class TaskPriority(Enum):
    """任务优先级"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"       # 待处理
    ASSIGNED = "assigned"     # 已分配
    IN_PROGRESS = "in_progress"  # 进行中
    COMPLETED = "completed"   # 已完成
    FAILED = "failed"         # 失败
    CANCELLED = "cancelled"   # 已取消


@dataclass
class Task:
    """任务定义"""
    task_id: str
    task_type: str  # generate_geometry, recognize_cad, analyze_structural, etc.
    description: str
    priority: TaskPriority = TaskPriority.NORMAL

    # 任务数据
    input_data: Dict[str, Any] = field(default_factory=dict)
    output_data: Dict[str, Any] = field(default_factory=dict)

    # 状态
    status: TaskStatus = TaskStatus.PENDING
    assigned_team: Optional[str] = None
    progress: float = 0.0  # 0-1

    # 依赖
    depends_on: List[str] = field(default_factory=list)  # 依赖的任务 ID
    blocks: List[str] = field(default_factory=list)  # 阻塞的任务 ID

    # 时间
    created_at: datetime = field(default_factory=datetime.now)
    assigned_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    # 结果
    result: Optional['TaskResult'] = None
    error: Optional[str] = None

    # 质量
    quality_score: float = 1.0  # 0-1

    def is_ready(self) -> bool:
        """检查任务是否就绪（依赖已完成）"""
        return all(dep not in self.depends_on for dep in self.depends_on)

    def assign_to(self, team_id: str):
        """分配给团队"""
        self.assigned_team = team_id
        self.status = TaskStatus.ASSIGNED
        self.assigned_at = datetime.now()


@dataclass
class TaskResult:
    """任务结果"""
    task_id: str
    team_id: str
    success: bool
    output_data: Dict[str, Any] = field(default_factory=dict)
    processing_time: float = 0.0  # seconds
    quality_score: float = 1.0  # 0-1
    metrics: Dict[str, Any] = field(default_factory=dict)
    logs: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    # 附加数据
    file_outputs: List[Path] = field(default_factory=list)

    def add_log(self, message: str):
        """添加日志"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.logs.append(f"[{timestamp}] {message}")
        logger.info(f"[{self.team_id}] {message}")

    def add_error(self, error: str):
        """添加错误"""
        timestamp = datetime.now().strftime("%H:%M:%S")
        self.errors.append(f"[{timestamp}] {error}")
        logger.error(f"[{self.team_id}] {error}")


class TaskCoordinator:
    """
    任务协调器

    负责：
    1. 任务队列管理
    2. 团队调度
    3. 依赖处理
    4. 进度跟踪
    5. 结果汇总
    """

    def __init__(self, coordinator_id: str = "COORD-001"):
        self.coordinator_id = coordinator_id

        # 任务管理
        self.tasks: Dict[str, Task] = {}

        # 团队管理
        self.teams: Dict[str, AgentTeam] = {}

        # 回调
        self.on_task_complete: Optional[Callable] = None
        self.on_task_failed: Optional[Callable] = None

        # 统计
        self.total_tasks = 0
        self.completed_tasks = 0
        self.failed_tasks = 0

    def register_team(self, team: AgentTeam):
        """注册团队"""
        self.teams[team.team_id] = team
        logger.info(f"[{self.coordinator_id}] 注册团队: {team.team_id} ({team.role.value})")

    def create_task(
        self,
        task_type: str,
        description: str,
        input_data: Dict[str, Any],
        priority: TaskPriority = TaskPriority.NORMAL,
        depends_on: Optional[List[str]] = None,
    ) -> Task:
        """创建新任务"""
        task_id = f"TASK-{datetime.now().strftime('%Y%m%d%H%M%S')}-{len(self.tasks):04d}"

        task = Task(
            task_id=task_id,
            task_type=task_type,
            description=description,
            priority=priority,
            input_data=input_data,
            depends_on=depends_on or [],
        )

        self.tasks[task_id] = task
        self.total_tasks += 1

        logger.info(f"[{self.coordinator_id}] 创建任务: {task_id} - {description}")
        return task

    def assign_task(self, task_id: str) -> bool:
        """分配任务给合适的团队"""
        task = self.tasks.get(task_id)
        if not task:
            logger.error(f"[{self.coordinator_id}] 任务不存在: {task_id}")
            return False

        # 找到能处理的团队
        for team_id, team in self.teams.items():
            if team.can_handle_task(task):
                task.assign_to(team_id)
                team.current_task = task
                team.status = TeamStatus.WORKING
                logger.info(f"[{self.coordinator_id}] 分配 {task_id} -> {team_id}")
                return True

        logger.warning(f"[{self.coordinator_id}] 无可用团队处理 {task_id}")
        return False

    def execute_task(self, task_id: str) -> TaskResult:
        """执行任务"""
        task = self.tasks.get(task_id)
        if not task:
            return TaskResult(
                task_id=task_id,
                team_id="",
                success=False,
                errors=["Task not found"]
            )

        team_id = task.assigned_team
        team = self.teams.get(team_id)

        if not team:
            return TaskResult(
                task_id=task_id,
                team_id=team_id or "",
                success=False,
                errors=["Team not found"]
            )

        # 执行
        task.status = TaskStatus.IN_PROGRESS
        task.started_at = datetime.now()

        try:
            result = team.process_task(task)

            # 更新团队指标
            team.update_metrics(
                success=result.success,
                processing_time=result.processing_time,
                quality=result.quality_score
            )

            # 更新任务状态
            if result.success:
                task.status = TaskStatus.COMPLETED
                task.completed_at = datetime.now()
                task.progress = 1.0
                task.result = result
                task.quality_score = result.quality_score
                self.completed_tasks += 1
            else:
                task.status = TaskStatus.FAILED
                task.error = "; ".join(result.errors)
                self.failed_tasks += 1

            return result

        except Exception as e:
            logger.error(f"[{self.coordinator_id}] 任务 {task_id} 执行失败: {e}")
            task.status = TaskStatus.FAILED
            task.error = str(e)
            self.failed_tasks += 1

            return TaskResult(
                task_id=task_id,
                team_id=team_id,
                success=False,
                errors=[str(e)]
            )

        finally:
            team.status = TeamStatus.IDLE
            team.current_task = None

    def run_workflow(
        self,
        workflow_steps: List[Dict[str, Any]],
        wait_for_completion: bool = True,
    ) -> Dict[str, TaskResult]:
        """
        运行工作流

        Args:
            workflow_steps: 工作流步骤定义
                [{"type": "task_type", "desc": "...", "data": {...}, "depends": [...]}]
            wait_for_completion: 是否等待完成

        Returns:
            所有任务的结果 {task_id: TaskResult}
        """
        logger.info(f"[{self.coordinator_id}] 开始工作流: {len(workflow_steps)} 个步骤")

        # 创建任务
        task_map = {}  # step_id -> task_id
        workflow_task_ids = []  # 本次工作流的任务 ID 列表（保持顺序）

        for i, step in enumerate(workflow_steps):
            step_id = step.get("id", f"step_{i}")

            # 解析依赖 - 将 step id 转换为 task id
            depends_on = []
            for dep_step_id in step.get("depends", []):
                if dep_step_id in task_map:
                    depends_on.append(task_map[dep_step_id])

            task = self.create_task(
                task_type=step["type"],
                description=step["desc"],
                input_data=step.get("data", {}).copy(),  # Copy to avoid mutation
                priority=step.get("priority", TaskPriority.NORMAL),
                depends_on=depends_on,
            )
            task_map[step_id] = task.task_id
            workflow_task_ids.append(task.task_id)

        # 执行任务 - 使用拓扑排序处理依赖
        results = {}
        if wait_for_completion:
            pending_tasks = set(workflow_task_ids)
            completed_tasks = set()

            while pending_tasks:
                # 找到所有依赖已完成的任务
                ready_tasks = []
                for task_id in list(pending_tasks):
                    task = self.tasks[task_id]
                    # 检查所有依赖是否已完成
                    deps_completed = all(dep in completed_tasks for dep in task.depends_on)
                    if deps_completed:
                        ready_tasks.append(task_id)

                if not ready_tasks:
                    # 没有就绪的任务，可能存在循环依赖或未满足的依赖
                    logger.warning(f"[{self.coordinator_id}] 没有就绪的任务，剩余: {pending_tasks}")
                    break

                # 执行就绪的任务
                for task_id in ready_tasks:
                    pending_tasks.discard(task_id)

                    task = self.tasks[task_id]

                    print(f"  [{len(completed_tasks)+1}] 执行任务: {task.task_type} ({task.description[:30]})")

                    # 从依赖任务收集输出数据
                    for dep_task_id in task.depends_on:
                        dep_result = results.get(dep_task_id)
                        if dep_result and dep_result.success:
                            # 合并输出数据到输入
                            if dep_result.file_outputs:
                                # 如果有文件输出，特别处理
                                task.input_data["step_file"] = str(dep_result.file_outputs[0])
                            # 合并其他输出数据
                            task.input_data.update(dep_result.output_data)

                    if self.assign_task(task_id):
                        result = self.execute_task(task_id)
                        results[task_id] = result
                        completed_tasks.add(task_id)

                        status = "✅" if result.success else "❌"
                        print(f"      {status} {result.team_id} | 质量: {result.quality_score:.0%} | 耗时: {result.processing_time:.2f}s")

                        # 触发回调
                        if result.success and self.on_task_complete:
                            self.on_task_complete(task, result)
                        elif not result.success and self.on_task_failed:
                            self.on_task_failed(task, result)

        return results

    def get_status(self) -> Dict[str, Any]:
        """获取协调器状态"""
        pending = self.total_tasks - self.completed_tasks - self.failed_tasks
        return {
            "coordinator_id": self.coordinator_id,
            "total_tasks": self.total_tasks,
            "completed": self.completed_tasks,
            "failed": self.failed_tasks,
            "pending": max(0, pending),
            "teams": {
                team_id: team.get_status_report()
                for team_id, team in self.teams.items()
            },
        }

    def get_team(self, team_id: str) -> Optional[AgentTeam]:
        """获取团队"""
        return self.teams.get(team_id)
