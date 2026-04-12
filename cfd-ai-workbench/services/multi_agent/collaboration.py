"""
Multi-Agent Collaboration - 复盘与优化机制

支持迭代、复盘、持续改进的多 Agent 协作。
"""

from .agent_team import AgentTeam, TeamRole, TeamStatus, TeamCapability
from .task_coordinator import Task, TaskResult, TaskCoordinator

__all__ = [
    "AgentTeam",
    "TeamRole",
    "TeamStatus",
    "TeamCapability",
    "Task",
    "TaskResult",
    "TaskCoordinator",
]
