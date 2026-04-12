"""
通知管理器

处理任务进度、完成状态等的实时通知。
支持 WebSocket、轮询等多种通知方式。
"""

from __future__ import annotations

import logging
import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set
from collections import defaultdict

logger = logging.getLogger(__name__)


class NotificationType(Enum):
    """通知类型"""
    TASK_CREATED = "task_created"
    TASK_STARTED = "task_started"
    TASK_PROGRESS = "task_progress"
    TASK_COMPLETED = "task_completed"
    TASK_FAILED = "task_failed"
    TASK_CANCELLED = "task_cancelled"
    WARNING = "warning"
    INFO = "info"


@dataclass
class Notification:
    """通知消息"""
    notification_id: str = ""
    type: NotificationType = NotificationType.INFO
    title: str = ""
    message: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)
    user_id: Optional[str] = None
    read: bool = False

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "notification_id": self.notification_id,
            "type": self.type.value,
            "title": self.title,
            "message": self.message,
            "data": self.data,
            "timestamp": self.timestamp.isoformat(),
            "user_id": self.user_id,
            "read": self.read,
        }


class WebSocketConnectionManager:
    """
    WebSocket 连接管理器

    管理活跃的 WebSocket 连接，支持广播和定向发送。
    """

    def __init__(self):
        # user_id -> {connection_id -> websocket}
        self.connections: Dict[str, Dict[str, Any]] = defaultdict(dict)
        self._connection_to_user: Dict[str, str] = {}

    async def connect(self, websocket: Any, user_id: str, connection_id: str = None) -> str:
        """
        连接 WebSocket

        Returns:
            connection_id
        """
        if connection_id is None:
            connection_id = f"conn-{id(websocket)}"

        self.connections[user_id][connection_id] = websocket
        self._connection_to_user[connection_id] = user_id

        logger.info(f"WebSocket connected: {user_id}/{connection_id}")
        return connection_id

    def disconnect(self, connection_id: str, user_id: Optional[str] = None) -> None:
        """断开 WebSocket 连接"""
        if user_id and connection_id in self.connections.get(user_id, {}):
            del self.connections[user_id][connection_id]
            logger.debug(f"WebSocket disconnected: {user_id}/{connection_id}")

        if connection_id in self._connection_to_user:
            del self._connection_to_user[connection_id]

    async def send_to_user(
        self,
        user_id: str,
        notification: Notification,
    ) -> None:
        """向特定用户发送通知"""
        connections = self.connections.get(user_id, {})

        for connection_id, websocket in connections.items():
            try:
                await websocket.send_json(notification.to_dict())
            except Exception as e:
                logger.warning(f"Failed to send to {connection_id}: {e}")
                self.disconnect(connection_id, user_id)

    async def broadcast(
        self,
        notification: Notification,
        exclude_users: Optional[Set[str]] = None,
    ) -> None:
        """广播通知给所有连接的用户"""
        exclude_users = exclude_users or set()

        for user_id in list(self.connections.keys()):
            if user_id not in exclude_users:
                await self.send_to_user(user_id, notification)

    async def get_user_connections(self, user_id: str) -> List[Any]:
        """获取用户的所有连接"""
        return list(self.connections.get(user_id, {}).values())


class NotificationManager:
    """
    通知管理器

    管理通知的创建、分发和持久化。
    """

    def __init__(self):
        self.websocket_manager = WebSocketConnectionManager()
        self.notification_history: List[Notification] = []
        self.max_history = 1000

    def create_notification(
        self,
        type: NotificationType,
        title: str,
        message: str,
        data: Dict[str, Any] = None,
        user_id: Optional[str] = None,
    ) -> Notification:
        """
        创建新通知

        Args:
            type: 通知类型
            title: 标题
            message: 消息内容
            data: 附加数据
            user_id: 目标用户ID

        Returns:
            Notification 对象
        """
        import uuid

        notification = Notification(
            notification_id=f"notif-{uuid.uuid4().hex[:12]}",
            type=type,
            title=title,
            message=message,
            data=data or {},
            user_id=user_id,
        )

        # 添加到历史记录
        self.notification_history.append(notification)

        # 限制历史记录大小
        if len(self.notification_history) > self.max_history:
            self.notification_history = self.notification_history[-self.max_history :]

        return notification

    async def send_notification(
        self,
        notification: Notification,
    ) -> None:
        """
        发送通知

        如果有指定用户，通过 WebSocket 发送；否则广播给所有用户。
        """
        if notification.user_id:
            await self.websocket_manager.send_to_user(
                notification.user_id,
                notification,
            )
        else:
            # 广播给所有用户
            await self.websocket_manager.broadcast(notification)

    async def send_progress_update(
        self,
        task_id: str,
        progress: float,
        message: str,
        user_id: Optional[str] = None,
        details: Dict[str, Any] = None,
    ) -> None:
        """
        发送进度更新通知

        Args:
            task_id: 任务ID
            progress: 进度百分比
            message: 进度消息
            user_id: 用户ID
            details: 详细信息
        """
        notification = self.create_notification(
            type=NotificationType.TASK_PROGRESS,
            title=f"Task Progress: {task_id}",
            message=message,
            user_id=user_id,
            data={"task_id": task_id, "progress": progress, **(details or {})},
        )

        await self.send_notification(notification)

    async def send_task_completed(
        self,
        task_id: str,
        user_id: Optional[str] = None,
        success: bool = True,
        result_data: Optional[Dict[str, Any]] = None,
    ) -> None:
        """发送任务完成通知"""
        notification = self.create_notification(
            type=NotificationType.TASK_COMPLETED if success else NotificationType.TASK_FAILED,
            title=f"Task {'Completed' if success else 'Failed'}: {task_id}",
            message=f"Task {task_id} has {'completed successfully' if success else 'failed'}",
            user_id=user_id,
            data={"task_id": task_id, "success": success, **(result_data or {})},
        )

        await self.send_notification(notification)

    async def send_error_notification(
        self,
        title: str,
        message: str,
        severity: str = "error",
        user_id: Optional[str] = None,
        details: Dict[str, Any] = None,
    ) -> None:
        """发送错误通知"""
        notification_type = (
            NotificationType.WARNING if severity == "warning" else NotificationType.INFO
        )

        notification = self.create_notification(
            type=notification_type,
            title=title,
            message=message,
            user_id=user_id,
            data={"severity": severity, **(details or {})},
        )

        await self.send_notification(notification)

    def get_user_notifications(
        self,
        user_id: str,
        unread_only: bool = False,
        limit: int = 50,
    ) -> List[Notification]:
        """获取用户的通知"""
        user_notifications = [
            n for n in self.notification_history
            if n.user_id == user_id and (not unread_only or not n.read)
        ]
        return user_notifications[-limit:]

    def mark_as_read(self, notification_id: str, user_id: str) -> bool:
        """标记通知为已读"""
        for notification in self.notification_history:
            if notification.notification_id == notification_id and notification.user_id == user_id:
                notification.read = True
                return True
        return False

    async def get_connection_count(self) -> Dict[str, int]:
        """获取连接统计"""
        user_counts = {
            user_id: len(connections)
            for user_id, connections in self.websocket_manager.connections.items()
        }
        return user_counts


# 全局通知管理器实例
_global_manager: Optional[NotificationManager] = None


def get_notification_manager() -> NotificationManager:
    """获取全局通知管理器"""
    global _global_manager
    if _global_manager is None:
        _global_manager = NotificationManager()
    return _global_manager
