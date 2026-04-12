"""
Agent Team - 每个 Agent 团队的基础类

定义团队角色、状态和接口规范。
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class TeamRole(Enum):
    """团队角色类型"""
    GEOMETRY_GENERATOR = "geometry_generator"     # 几何生成
    CAD_RECOGNIZER = "cad_recognizer"             # CAD 识别
    STRUCTURAL_ANALYST = "structural_analyst"       # 结构分析
    THERMAL_ANALYST = "thermal_analyst"             # 热分析
    ACCOUSTICS_ANALYST = "acoustics_analyst"       # 声学分析
    QUALITY_ASSURANCE = "quality_assurance"         # 质量保证
    COORDINATOR = "coordinator"                     # 协调器


class TeamStatus(Enum):
    """团队状态"""
    IDLE = "idle"               # 空闲
    WORKING = "working"         # 工作中
    WAITING = "waiting"         # 等待依赖
    COMPLETED = "completed"     # 已完成
    ERROR = "error"             # 错误
    BLOCKED = "blocked"         # 阻塞


@dataclass
class TeamCapability:
    """团队能力描述"""
    can_generate_geometry: bool = False
    can_recognize_cad: bool = False
    can_analyze_structural: bool = False
    can_analyze_thermal: bool = False
    can_analyze_acoustics: bool = False
    can_validate_quality: bool = False

    def get_description(self) -> str:
        """获取能力描述"""
        caps = []
        if self.can_generate_geometry:
            caps.append("几何生成")
        if self.can_recognize_cad:
            caps.append("CAD识别")
        if self.can_analyze_structural:
            caps.append("结构分析")
        if self.can_analyze_thermal:
            caps.append("热分析")
        if self.can_analyze_acoustics:
            caps.append("声学分析")
        if self.can_validate_quality:
            caps.append("质量验证")
        return ", ".join(caps) if caps else "无"


@dataclass
class TeamMetrics:
    """团队性能指标"""
    tasks_completed: int = 0
    tasks_failed: int = 0
    avg_processing_time: float = 0.0  # seconds
    avg_quality_score: float = 0.0  # 0-1
    last_updated: datetime = field(default_factory=datetime.now)

    def get_success_rate(self) -> float:
        """获取成功率"""
        total = self.tasks_completed + self.tasks_failed
        return self.tasks_completed / total if total > 0 else 1.0


class AgentTeam(ABC):
    """
    Agent 团队基类

    每个 Agent 团队负责特定领域，通过标准化接口协作。
    """

    def __init__(self, team_id: str, role: TeamRole):
        self.team_id = team_id
        self.role = role
        self.status = TeamStatus.IDLE
        self.metrics = TeamMetrics()
        self.capabilities = self._define_capabilities()
        self.current_task: Optional[Task] = None
        self.dependencies: List[str] = []  # 依赖的其他团队 ID

    @abstractmethod
    def _define_capabilities(self) -> TeamCapability:
        """定义团队能力"""
        return TeamCapability()

    @abstractmethod
    def process_task(self, task: 'Task') -> 'TaskResult':
        """
        处理任务

        Args:
            task: 要处理的任务

        Returns:
            TaskResult 处理结果
        """
        pass

    def can_handle_task(self, task: 'Task') -> bool:
        """判断是否能处理该任务"""
        # 检查状态
        if self.status not in [TeamStatus.IDLE, TeamStatus.COMPLETED]:
            return False

        # 检查能力匹配
        task_type = task.task_type

        if task_type == "generate_geometry":
            return self.capabilities.can_generate_geometry
        elif task_type == "recognize_cad":
            return self.capabilities.can_recognize_cad
        elif task_type == "analyze_structural":
            return self.capabilities.can_analyze_structural
        elif task_type == "analyze_thermal":
            return self.capabilities.can_analyze_thermal
        elif task_type == "analyze_acoustics":
            return self.capabilities.can_analyze_acoustics
        elif task_type == "validate_quality":
            return self.capabilities.can_validate_quality

        return False

    def update_metrics(self, success: bool, processing_time: float, quality: float = 1.0):
        """更新性能指标"""
        if success:
            self.metrics.tasks_completed += 1
        else:
            self.metrics.tasks_failed += 1

        # 更新平均处理时间
        n = self.metrics.tasks_completed + self.metrics.tasks_failed
        self.metrics.avg_processing_time = (
            (self.metrics.avg_processing_time * (n - 1) + processing_time) / n
        )

        # 更新平均质量
        self.metrics.avg_quality_score = (
            (self.metrics.avg_quality_score * (n - 1) + quality) / n
        )

        self.metrics.last_updated = datetime.now()

    def get_status_report(self) -> Dict[str, Any]:
        """获取状态报告"""
        return {
            "team_id": self.team_id,
            "role": self.role.value,
            "status": self.status.value,
            "capabilities": self.capabilities.get_description(),
            "success_rate": f"{self.metrics.get_success_rate():.1%}",
            "tasks_completed": self.metrics.tasks_completed,
            "avg_processing_time": f"{self.metrics.avg_processing_time:.2f}s",
            "avg_quality": f"{self.metrics.avg_quality_score:.2%}",
        }

    def __repr__(self) -> str:
        return f"{self.role.value}({self.team_id})"
