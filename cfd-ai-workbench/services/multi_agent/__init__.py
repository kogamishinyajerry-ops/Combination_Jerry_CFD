"""
Multi-Agent Collaboration Framework

多 Agent 协作框架 - 支持团队分工、并行处理、迭代优化

团队结构:
┌─────────────────────────────────────────────────────────────┐
│                     Task Coordinator (任务协调器)               │
├─────────────────────────────────────────────────────────────┤
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐    │
│  │Geometry   │  │   CAD    │  │ Structural│  │  Thermal  │    │
│  │  Team     │  │  Team    │  │   Team   │  │   Team   │    │
│  └──────────┘  └──────────┘  └──────────┘  └──────────┘    │
│  ┌──────────┐  ┌──────────┐                                   │
│  │Acoustics  │  │    QA    │                                   │
│  │  Team     │  │   Team   │                                   │
│  └──────────┘  └──────────┘                                   │
└─────────────────────────────────────────────────────────────┘

工作流:
  Task -> Coordinator -> Parallel Teams -> Results -> QA -> Report
                                              |
                                              v
                                          Retrospective -> Optimization

Author: Multi-Agent Framework Team
Date: 2026-03-24
"""

from .agent_team import AgentTeam, TeamRole, TeamStatus
from .task_coordinator import TaskCoordinator, Task, TaskPriority, TaskResult
from .retrospective import Retrospective, ActionItem, ImprovementPlan

__all__ = [
    # Core Framework
    "AgentTeam",
    "TeamRole",
    "TeamStatus",
    "TaskCoordinator",
    "Task",
    "TaskPriority",
    "TaskResult",
    "Retrospective",
    "ActionItem",
    "ImprovementPlan",
]
