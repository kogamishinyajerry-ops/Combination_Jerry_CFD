"""
异步服务混入类

为现有服务添加异步处理能力。
"""

from __future__ import annotations

import asyncio
import logging
from functools import wraps
from typing import Any, Awaitable, Callable, Optional, TypeVar, Union

from .task_queue import AsyncTask, TaskQueue, submit_task, TaskStatus
from .progress_tracker import ProgressTracker, get_progress_registry, ProgressRegistry
from .notification_manager import NotificationManager, get_notification_manager

logger = logging.getLogger(__name__)

T = TypeVar("T")
R = TypeVar("R")


class AsyncServiceMixin:
    """
    异步服务混入类

    为现有服务类添加异步处理能力，无需重写整个类。
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._task_queue: Optional[TaskQueue] = None
        self._progress_registry: Optional[ProgressRegistry] = None
        self._notification_manager: Optional[NotificationManager] = None

    @property
    def task_queue(self) -> TaskQueue:
        """获取任务队列（懒加载）"""
        if self._task_queue is None:
            self._task_queue = TaskQueue()
        return self._task_queue

    @property
    def progress_registry(self) -> ProgressRegistry:
        """获取进度注册表（懒加载）"""
        if self._progress_registry is None:
            self._progress_registry = get_progress_registry()
        return self._progress_registry

    @property
    def notification_manager(self) -> NotificationManager:
        """获取通知管理器（懒加载）"""
        if self._notification_manager is None:
            self._notification_manager = get_notification_manager()
        return self._notification_manager

    async def run_in_background(
        self,
        func: Callable[..., T],
        *args: Any,
        name: str = "",
        description: str = "",
        notify_on_complete: bool = False,
        user_id: str = None,
        **kwargs,
    ) -> AsyncTask:
        """
        在后台运行函数

        Args:
            func: 要执行的函数
            *args: 位置参数
            name: 任务名称
            description: 任务描述
            notify_on_complete: 完成时是否发送通知
            user_id: 用户ID（用于通知）
            **kwargs: 关键字参数

        Returns:
            AsyncTask 对象
        """
        # 创建进度跟踪器
        task_id = f"bg-{id(func)}"

        if notify_on_complete and user_id:
            # 创建进度跟踪器
            self.progress_registry.create_tracker(task_id, name)

        # 定义完成回调
        async def on_complete(task: AsyncTask) -> None:
            if notify_on_complete and user_id:
                await self.notification_manager.send_task_completed(
                    task_id=task_id,
                    user_id=user_id,
                    success=task.status == TaskStatus.COMPLETED,
                    result_data={"result": str(task.result)[:200] if task.result else None},
                )

        # 提交任务
        task = await self.task_queue.submit(
            func,
            args=args,
            kwargs=kwargs,
            task_id=task_id,
            name=name,
            description=description,
            on_complete=on_complete,
        )

        logger.info(f"Background task {task_id} started for {name or func.__name__}")
        return task

    async def run_with_progress(
        self,
        func: Callable[[ProgressTracker], T],
        *args: Any,
        name: str = "",
        description: str = "",
        user_id: str = "",
        **kwargs,
    ) -> AsyncTask:
        """
        在后台运行带进度更新的函数

        函数需要接受 ProgressTracker 参数来报告进度。

        Args:
            func: 带进度跟踪的函数
            *args: 位置参数
            name: 任务名称
            description: 任务描述
            user_id: 用户ID

        Returns:
            AsyncTask 对象
        """
        task_id = f"prog-{id(func)}"

        # 创建进度跟踪器
        tracker = self.progress_registry.create_tracker(task_id, name)

        # 定义进度回调
        async def progress_callback(update):
            await self.notification_manager.send_progress_update(
                task_id=task_id,
                progress=update.current,
                message=update.message,
                user_id=user_id,
                details=update.details,
            )

        # 包装函数以支持进度跟踪
        async def wrapped_func():
            return await func(tracker, *args, **kwargs)

        # 提交任务
        task = await self.task_queue.submit(
            wrapped_func,
            name=name,
            description=description,
            task_id=task_id,
            on_progress=progress_callback,
        )

        return task

    async def wait_for_task(
        self,
        task_id: str,
        timeout: Optional[float] = None,
        poll_interval: float = 0.5,
    ) -> AsyncTask:
        """
        等待任务完成

        Args:
            task_id: 任务ID
            timeout: 超时时间（秒）
            poll_interval: 轮询间隔

        Returns:
            完成的 AsyncTask 对象
        """
        return await self.task_queue.wait_for_task(task_id, timeout, poll_interval)

    async def cancel_task(self, task_id: str) -> bool:
        """
        取消后台任务

        Args:
            task_id: 任务ID

        Returns:
            是否成功取消
        """
        return await self.task_queue.cancel_task(task_id)


def async_service(
    name: str = "",
    description: str = "",
    notify_on_complete: bool = False,
):
    """
    异步服务装饰器

    将同步方法转换为后台任务执行。

    Usage:
        @async_service(name="export_results", notify_on_complete=True)
        async def export_results_service(data):
            return self._do_export(data)
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(self, *args, **kwargs):
            # 提取 user_id（如果有的话）
            user_id = kwargs.pop("user_id", None)

            return await self.run_in_background(
                func,
                *args,
                name=name,
                description=description,
                notify_on_complete=notify_on_complete,
                user_id=user_id,
                **kwargs,
            )

        return wrapper
    return decorator


def with_progress(
    name: str = "",
    description: str = "",
):
    """
    带进度更新的异步服务装饰器

    用于长时间运行的任务，需要报告进度。

    Usage:
        @with_progress(name="mesh_generation", description="Generate mesh")
        async def mesh_generation_service(self, progress: ProgressTracker, data):
            progress.update(10, "Starting mesh generation...")
            ...
            progress.update(100, "Mesh generation complete")
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(self, *args, **kwargs):
            # 提取 user_id
            user_id = kwargs.pop("user_id", None)

            # 如果函数已经接受 progress_tracker 参数，直接使用
            import inspect
            sig = inspect.signature(func)
            if "progress_tracker" in sig.parameters or "progress" in sig.parameters:
                # 函数已经支持进度跟踪
                return await self.run_with_progress(
                    func,
                    *args,
                    name=name,
                    description=description,
                    user_id=user_id,
                    **kwargs,
                )
            else:
                # 需要包装函数以添加进度跟踪
                return await self.run_in_background(
                    func,
                    *args,
                    name=name,
                    description=description,
                    notify_on_complete=True,
                    user_id=user_id,
                    **kwargs,
                )

        return wrapper
    return decorator
