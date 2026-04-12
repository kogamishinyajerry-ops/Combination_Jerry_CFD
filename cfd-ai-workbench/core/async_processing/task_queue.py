"""
异步任务队列系统

支持后台任务执行、状态跟踪和结果存储。
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Awaitable, Callable, Dict, List, Optional
import json

logger = logging.getLogger(__name__)


class TaskStatus(Enum):
    """任务状态"""
    PENDING = "pending"       # 等待执行
    RUNNING = "running"       # 执行中
    COMPLETED = "completed"   # 已完成
    FAILED = "failed"         # 失败
    CANCELLED = "cancelled"   # 已取消
    TIMEOUT = "timeout"       # 超时


class TaskPriority(Enum):
    """任务优先级"""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    URGENT = 4


@dataclass
class ProgressUpdate:
    """进度更新"""
    current: float  # 当前进度 (0-100)
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class AsyncTask:
    """
    异步任务

    表示一个可在后台执行的任务。
    """

    def __init__(
        self,
        func: Callable,
        args: tuple = (),
        kwargs: dict = None,
        task_id: str = None,
        name: str = "",
        description: str = "",
        priority: TaskPriority = TaskPriority.NORMAL,
        timeout: Optional[float] = None,
        metadata: Dict[str, Any] = None,
        on_progress: Optional[Callable[[ProgressUpdate], None]] = None,
        on_complete: Optional[Callable] = None,
        on_error: Optional[Callable[[Exception], None]] = None,
    ):
        self.task_id = task_id or f"task-{uuid.uuid4().hex[:12]}"
        self.name = name or func.__name__
        self.description = description
        self.func = func
        self.args = args
        self.kwargs = kwargs or {}
        self.priority = priority
        self.timeout = timeout
        self.metadata = metadata or {}
        self.on_progress = on_progress
        self.on_complete = on_complete
        self.on_error = on_error

        # 状态
        self.status = TaskStatus.PENDING
        self.progress = 0.0
        self.result = None
        self.error: Optional[Exception] = None
        self.created_at = datetime.utcnow()
        self.started_at: Optional[datetime] = None
        self.completed_at: Optional[datetime] = None
        self.progress_history: List[ProgressUpdate] = []

    async def execute(self) -> Any:
        """执行任务"""
        self.status = TaskStatus.RUNNING
        self.started_at = datetime.utcnow()

        try:
            # 如果有超时设置，使用 asyncio.wait_for
            if self.timeout:
                result = await asyncio.wait_for(
                    self._execute_with_progress(),
                    timeout=self.timeout,
                )
            else:
                result = await self._execute_with_progress()

            self.status = TaskStatus.COMPLETED
            self.completed_at = datetime.utcnow()
            self.result = result

            # 调用完成回调
            if self.on_complete:
                if asyncio.iscoroutinefunction(self.on_complete):
                    await self.on_complete(self)
                else:
                    self.on_complete(self)

            return result

        except asyncio.TimeoutError as e:
            self.status = TaskStatus.TIMEOUT
            self.completed_at = datetime.utcnow()
            self.error = e
            raise

        except Exception as e:
            self.status = TaskStatus.FAILED
            self.completed_at = datetime.utcnow()
            self.error = e

            # 调用错误回调
            if self.on_error:
                if asyncio.iscoroutinefunction(self.on_error):
                    await self.on_error(self)
                else:
                    self.on_error(self)

            raise

    async def _execute_with_progress(self) -> Any:
        """执行任务并支持进度更新"""
        # 包装函数以支持进度跟踪
        if asyncio.iscoroutinefunction(self.func):
            result = await self.func(*self.args, **self.kwargs)
        else:
            # 同步函数在线程池中执行
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None, lambda: self.func(*self.args, **self.kwargs)
            )
        return result

    def update_progress(self, progress: float, message: str = "", details: Dict = None) -> None:
        """更新任务进度"""
        self.progress = max(0, min(100, progress))
        update = ProgressUpdate(
            current=progress,
            message=message,
            details=details or {},
        )
        self.progress_history.append(update)

        # 调用进度回调
        if self.on_progress:
            if asyncio.iscoroutinefunction(self.on_progress):
                # 需要在事件循环中调用
                try:
                    loop = asyncio.get_event_loop()
                    loop.create_task(self.on_progress(update))
                except RuntimeError:
                    pass  # 没有事件循环
            else:
                self.on_progress(update)

    def cancel(self) -> None:
        """取消任务"""
        if self.status == TaskStatus.PENDING:
            self.status = TaskStatus.CANCELLED
            self.completed_at = datetime.utcnow()
            logger.info(f"Task {self.task_id} cancelled")

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典（用于序列化）"""
        return {
            "task_id": self.task_id,
            "name": self.name,
            "description": self.description,
            "status": self.status.value,
            "progress": self.progress,
            "priority": self.priority.value,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "metadata": self.metadata,
        }


class TaskQueue:
    """
    异步任务队列

    管理后台任务的执行、优先级调度和并发控制。
    """

    def __init__(
        self,
        max_concurrent_tasks: int = 4,
        max_queue_size: int = 1000,
    ):
        self.max_concurrent_tasks = max_concurrent_tasks
        self.max_queue_size = max_queue_size

        # 任务队列
        self.pending_tasks: List[AsyncTask] = []
        self.running_tasks: Dict[str, AsyncTask] = {}
        self.completed_tasks: Dict[str, AsyncTask] = {}

        # 工作线程池
        self._semaphore = asyncio.Semaphore(max_concurrent_tasks)
        self._worker_task: Optional[asyncio.Task] = None

        # 回调注册
        self.on_task_added: List[Callable[[AsyncTask], None]] = []
        self.on_task_started: List[Callable[[AsyncTask], None]] = []
        self.on_task_progress: List[Callable[[AsyncTask, ProgressUpdate], None]] = []
        self.on_task_completed: List[Callable[[AsyncTask], None]] = []

    async def submit(
        self,
        func: Callable,
        args: tuple = (),
        kwargs: dict = None,
        **task_kwargs,
    ) -> AsyncTask:
        """
        提交新任务到队列

        Returns:
            创建的 AsyncTask 对象
        """
        task = AsyncTask(
            func=func,
            args=args,
            kwargs=kwargs,
            **task_kwargs,
        )

        # 检查队列大小
        if len(self.pending_tasks) >= self.max_queue_size:
            raise RuntimeError("Task queue is full")

        # 添加到队列
        self.pending_tasks.append(task)

        # 按优先级排序
        self._sort_pending_tasks()

        # 触发回调
        for callback in self.on_task_added:
            callback(task)

        # 启动处理（如果未启动）
        if self._worker_task is None:
            self._worker_task = asyncio.create_task(self._worker())

        logger.info(f"Task {task.task_id} submitted to queue")
        return task

    async def get_task_status(
        self,
        task_id: str,
    ) -> Optional[AsyncTask]:
        """
        获取任务状态

        Returns:
            AsyncTask 对象，如果不存在返回 None
        """
        # 搜索所有任务
        if task_id in self.running_tasks:
            return self.running_tasks[task_id]
        elif task_id in self.completed_tasks:
            return self.completed_tasks[task_id]
        else:
            # 在待处理任务中查找
            for task in self.pending_tasks:
                if task.task_id == task_id:
                    return task
        return None

    async def cancel_task(self, task_id: str) -> bool:
        """
        取消任务

        Returns:
            是否成功取消
        """
        # 查找任务
        task = None
        if task_id in self.running_tasks:
            task = self.running_tasks[task_id]
        else:
            for i, t in enumerate(self.pending_tasks):
                if t.task_id == task_id:
                    task = self.pending_tasks.pop(i)
                    break

        if task:
            task.cancel()
            self.completed_tasks[task_id] = task
            logger.info(f"Task {task_id} cancelled")
            return True
        return False

    async def wait_for_task(
        self,
        task_id: str,
        timeout: Optional[float] = None,
        poll_interval: float = 1.0,
    ) -> AsyncTask:
        """
        等待任务完成

        Args:
            task_id: 任务ID
            timeout: 超时时间（秒）
            poll_interval: 轮询间隔（秒）

        Returns:
            完成的 AsyncTask 对象
        """
        start_time = datetime.utcnow()

        while True:
            task = await self.get_task_status(task_id)

            if not task:
                raise ValueError(f"Task {task_id} not found")

            if task.status in (TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED, TaskStatus.TIMEOUT):
                return task

            # 检查超时
            elapsed = (datetime.utcnow() - start_time).total_seconds()
            if timeout and elapsed > timeout:
                raise asyncio.TimeoutError(f"Task {task_id} timed out after {timeout}s")

            await asyncio.sleep(poll_interval)

    def _sort_pending_tasks(self) -> None:
        """按优先级排序待处理任务"""
        self.pending_tasks.sort(
            key=lambda t: (
                -t.priority.value,  # 高优先级在前
                t.created_at.timestamp(),  # 早创建的在前
            )
        )

    async def _worker(self) -> None:
        """工作协程 - 处理队列中的任务"""
        logger.info("Task queue worker started")

        while True:
            # 等待可用槽位
            await self._semaphore.acquire()

            try:
                # 获取下一个待处理任务
                if not self.pending_tasks:
                    await asyncio.sleep(0.1)
                    self._semaphore.release()
                    continue

                task = self.pending_tasks.pop(0)

                # 移动到运行任务
                self.running_tasks[task.task_id] = task

                # 触发开始回调
                for callback in self.on_task_started:
                    callback(task)

                # 执行任务
                try:
                    result = await task.execute()

                    # 触发完成回调
                    for callback in self.on_task_completed:
                        callback(task)

                except Exception as e:
                    logger.error(f"Task {task.task_id} failed: {e}")

                finally:
                    # 从运行任务移到已完成
                    del self.running_tasks[task.task_id]
                    self.completed_tasks[task.task_id] = task

                    # 释放槽位
                    self._semaphore.release()

            except Exception as e:
                logger.error(f"Worker error: {e}")
                self._semaphore.release()
                await asyncio.sleep(1)

    async def shutdown(self, wait_for_completion: bool = False) -> None:
        """关闭任务队列"""
        logger.info("Shutting down task queue...")

        # 取消所有待处理任务
        for task in self.pending_tasks:
            task.cancel()
            self.completed_tasks[task.task_id] = task

        if wait_for_completion:
            # 等待运行中的任务完成
            while self.running_tasks:
                await asyncio.sleep(0.5)

        # 停止工作协程
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass

        logger.info("Task queue shutdown complete")

    async def get_queue_info(self) -> Dict[str, Any]:
        """获取队列信息"""
        return {
            "pending": len(self.pending_tasks),
            "running": len(self.running_tasks),
            "completed": len(self.completed_tasks),
            "max_concurrent": self.max_concurrent_tasks,
            "queue_capacity": self.max_queue_size,
        }


# 全局任务队列实例
_global_queue: Optional[TaskQueue] = None


def get_task_queue() -> TaskQueue:
    """获取全局任务队列实例"""
    global _global_queue
    if _global_queue is None:
        _global_queue = TaskQueue()
    return _global_queue


async def submit_task(
    func: Callable,
    *args,
    **kwargs,
) -> AsyncTask:
    """
    提交任务到全局队列的便捷函数

    Args:
        func: 要执行的函数
        *args: 位置参数
        **kwargs: 关键字参数（会传递给 AsyncTask）

    Returns:
        创建的 AsyncTask 对象
    """
    queue = get_task_queue()
    return await queue.submit(func, args, kwargs)
