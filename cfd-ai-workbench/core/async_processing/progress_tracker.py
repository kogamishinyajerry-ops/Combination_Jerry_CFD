"""
进度跟踪器

跟踪长时间运行任务的进度，支持实时更新和历史记录。
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional
from collections import deque

logger = logging.getLogger(__name__)


@dataclass
class ProgressUpdate:
    """进度更新"""
    current: float  # 当前进度 (0-100)
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


class ProgressTracker:
    """
    进度跟踪器

    管理单个任务的进度跟踪和历史记录。
    """

    def __init__(
        self,
        task_id: str,
        task_name: str = "",
        total_steps: int = 100,
    ):
        self.task_id = task_id
        self.task_name = task_name
        self.total_steps = total_steps
        self.current_step = 0
        self.progress = 0.0

        # 进度历史（保留最近100条）
        self.history: deque[ProgressUpdate] = deque(maxlen=100)

        # 步骤定义
        self.steps: List[str] = []
        self.step_messages: Dict[int, str] = {}

    def add_step(self, step_name: str, weight: float = 1.0) -> None:
        """
        添加一个步骤

        Args:
            step_name: 步骤名称
            weight: 步骤权重（用于计算总进度）
        """
        self.steps.append(step_name)
        self.total_steps = sum(weight for _, _ in enumerate(self.steps)) or total_steps

    def update(
        self,
        current: float,
        message: str = "",
        details: Dict[str, Any] = None,
    ) -> ProgressUpdate:
        """
        更新进度

        Args:
            current: 当前进度 (0-100)
            message: 进度消息
            details: 详细信息

        Returns:
            ProgressUpdate 对象
        """
        self.progress = max(0, min(100, current))
        update = ProgressUpdate(
            current=self.progress,
            message=message,
            details=details or {},
        )
        self.history.append(update)
        logger.debug(f"[{self.task_id}] Progress: {self.progress:.1f}% - {message}")
        return update

    def increment_step(
        self,
        step_message: str = "",
        details: Dict[str, Any] = None,
    ) -> None:
        """
        前进到下一步骤

        Args:
            step_message: 步骤消息
            details: 详细信息
        """
        if self.current_step < len(self.steps):
            self.current_step += 1

        # 计算进度
        if self.steps:
            progress = (self.current_step / len(self.steps)) * 100
            message = step_message or self.steps[self.current_step - 1]
        else:
            progress = 0
            message = step_message

        self.update(progress, message, details)

    def get_latest_update(self) -> Optional[ProgressUpdate]:
        """获取最新进度更新"""
        if self.history:
            return self.history[-1]
        return None

    def get_history(self, limit: int = 10) -> List[ProgressUpdate]:
        """获取进度历史记录"""
        return list(self.history)[-limit:]


class ProgressRegistry:
    """
    进度注册表

    管理多个任务的进度跟踪器，支持查询和订阅。
    """

    def __init__(self):
        self.trackers: Dict[str, ProgressTracker] = {}
        self.subscribers: Dict[str, List[Callable]] = {}

    def create_tracker(
        self,
        task_id: str,
        task_name: str = "",
        total_steps: int = 100,
    ) -> ProgressTracker:
        """创建新的进度跟踪器"""
        tracker = ProgressTracker(task_id, task_name, total_steps)
        self.trackers[task_id] = tracker
        return tracker

    def get_tracker(self, task_id: str) -> Optional[ProgressTracker]:
        """获取任务跟踪器"""
        return self.trackers.get(task_id)

    def remove_tracker(self, task_id: str) -> None:
        """移除任务跟踪器"""
        if task_id in self.trackers:
            del self.trackers[task_id]

    def subscribe(
        self,
        task_id: str,
        callback: Callable[[ProgressUpdate], None],
    ) -> Callable[[], None]:
        """
        订阅任务进度更新

        Args:
            task_id: 任务ID
            callback: 进度更新回调函数

        Returns:
            取消订阅函数
        """
        if task_id not in self.subscribers:
            self.subscribers[task_id] = []

        self.subscribers[task_id].append(callback)

        def unsubscribe():
            if callback in self.subscribers.get(task_id, []):
                self.subscribers[task_id].remove(callback)

        return unsubscribe

    def notify(
        self,
        task_id: str,
        update: ProgressUpdate,
    ) -> None:
        """通知订阅者"""
        subscribers = self.subscribers.get(task_id, [])
        for callback in subscribers:
            try:
                callback(update)
            except Exception as e:
                logger.error(f"Error in progress callback: {e}")

    async def update_task_progress(
        self,
        task_id: str,
        progress: float,
        message: str = "",
        details: Dict[str, Any] = None,
    ) -> None:
        """
        更新任务进度并通知订阅者

        Args:
            task_id: 任务ID
            progress: 进度百分比
            message: 进度消息
            details: 详细信息
        """
        tracker = self.get_tracker(task_id)
        if tracker:
            update = tracker.update(progress, message, details)
            self.notify(task_id, update)


# 全局进度注册表
_global_registry: Optional[ProgressRegistry] = None


def get_progress_registry() -> ProgressRegistry:
    """获取全局进度注册表"""
    global _global_registry
    if _global_registry is None:
        _global_registry = ProgressRegistry()
    return _global_registry
